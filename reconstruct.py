import argparse
from pathlib import Path

import cv2
import numpy as np


def read_frames(video_path, max_width):
    capture = cv2.VideoCapture(str(video_path.resolve()))
    try:
        if not capture.isOpened():
            raise ValueError(f"Could not open video: {video_path}")

        frames = []
        while True:
            success, frame = capture.read()
            if not success:
                break
            height, width = frame.shape[:2]
            if max_width and width > max_width:
                height = max(1, round(height * max_width / width))
                frame = cv2.resize(frame, (max_width, height), interpolation=cv2.INTER_AREA)
            frames.append(frame)
    finally:
        capture.release()

    if len(frames) < 2:
        raise ValueError("The video must contain at least two readable frames.")
    return frames


def preprocess(frame):
    denoised = cv2.fastNlMeansDenoisingColored(frame, None, 10, 5, 5, 15)
    gray = cv2.cvtColor(denoised, cv2.COLOR_BGR2GRAY)
    _, foreground = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
    return cv2.bitwise_and(denoised, denoised, mask=foreground)


def frame_difference(previous, current, previous_gray, current_gray, blur_kernel):
    channel_error = np.square(previous.astype(np.float32) - current)
    appearance = np.sqrt(np.mean(channel_error @ np.array([0.4, 0.4, 0.2], np.float32)))

    previous_small = cv2.pyrDown(cv2.pyrDown(previous_gray))
    current_small = cv2.pyrDown(cv2.pyrDown(current_gray))
    if np.any(previous_small) and np.any(current_small):
        shift, _ = cv2.phaseCorrelate(previous_small, current_small)
        motion = np.linalg.norm(shift) * 100
    else:
        motion = 0.0

    blurred = cv2.filter2D(previous_gray, -1, blur_kernel, borderType=cv2.BORDER_CONSTANT)
    defocus = np.sqrt(np.mean(np.square(current_gray - blurred)))
    return appearance, motion, defocus


def detect_boundaries(frames, grays, threshold, min_interval):
    # The prototype uses a radius-one truncated Gaussian as its defocus model.
    x, y = np.meshgrid(np.arange(-1, 2), np.arange(-1, 2))
    radius_squared = x**2 + y**2
    blur_kernel = (2 / np.pi) * np.exp(-2 * radius_squared) * (radius_squared <= 1)
    frame_pairs = zip(frames[:-1], frames[1:], grays[:-1], grays[1:])
    adjacent_scores = [
        frame_difference(previous, current, previous_gray, current_gray, blur_kernel)
        for previous, current, previous_gray, current_gray in frame_pairs
    ]
    differences = np.array([(0.0, 0.0, 0.0), *adjacent_scores])
    maxima = differences.max(axis=0)
    denominators = np.where(maxima > 0, maxima, 1)
    appearance, motion, defocus = (differences / denominators).T
    alpha = np.minimum(motion / denominators[1], 1)
    beta = np.minimum(defocus / denominators[2], 1)
    scores = (
        (1 - alpha - beta + 2 * alpha * beta) * appearance
        + alpha * (1 - beta) * motion
        + beta * (1 - alpha) * defocus
    )

    boundaries = []
    frame = min_interval
    while frame <= len(frames) - min_interval:
        history = scores[max(0, frame - 2 * min_interval + 1):frame + 1]
        half_window = min_interval // 2
        neighborhood = scores[frame - half_window:frame + half_window + 1]
        if scores[frame] > 0 and scores[frame] == neighborhood.max():
            if scores[frame] >= min(threshold, history.mean()):
                boundaries.append(frame)
                frame += min_interval
                continue
        frame += 1
    return boundaries


def reconstruct_stack(frames, grays, start, stop, block_size):
    height, width = grays[0].shape
    rows = np.arange(0, height, block_size)
    columns = np.arange(0, width, block_size)
    row_blocks = np.arange(height) // block_size
    column_blocks = np.arange(width) // block_size
    best_score = np.zeros((len(rows), len(columns)), np.float32)
    best_frame = np.full(best_score.shape, -1, np.int32)

    for index in range(start, stop):
        gray = grays[index]
        horizontal = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        vertical = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        gradient = cv2.magnitude(horizontal, vertical)
        block_scores = np.add.reduceat(np.add.reduceat(gradient, rows, axis=0), columns, axis=1)
        sharper = (block_scores > 0) & (block_scores >= best_score)
        best_score[sharper] = block_scores[sharper]
        best_frame[sharper] = index

    depth = best_frame[row_blocks[:, None], column_blocks[None, :]]
    focused = np.zeros_like(frames[start])
    for index in range(start, stop):
        selected = depth == index
        focused[selected] = frames[index][selected]
    depth[~np.any(focused, axis=2)] = -1
    return focused, depth


def write_point_cloud(path, stacks):
    fields = [(axis, "<i4") for axis in ("x", "y", "z")]
    fields += [(channel, "u1") for channel in ("red", "green", "blue")]
    count = sum(np.count_nonzero(depth >= 0) for _, depth in stacks)
    header = (
        f"ply\nformat binary_little_endian 1.0\nelement vertex {count}\n"
        "property int x\nproperty int y\nproperty int z\n"
        "property uchar red\nproperty uchar green\nproperty uchar blue\nend_header\n"
    )
    with path.open("wb") as output:
        output.write(header.encode("ascii"))
        for image, depth in stacks:
            y, x = np.nonzero(depth >= 0)
            vertices = np.empty(len(x), dtype=fields)
            vertices["x"], vertices["y"], vertices["z"] = x, y, depth[y, x]
            vertices["blue"], vertices["green"], vertices["red"] = image[y, x].T
            vertices.tofile(output)


def main():
    parser = argparse.ArgumentParser(description="Reconstruct microscopy focus stacks from a video.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/demo"))
    parser.add_argument("--max-width", type=int, default=960, help="Maximum frame width (0 keeps the source size).")
    parser.add_argument("--threshold", type=float, default=0.45, help="Upper bound for the adaptive key-frame threshold.")
    parser.add_argument("--min-interval", type=int, default=5, help="Minimum number of frames per automatic stack.")
    parser.add_argument("--block-size", type=int, default=5, help="Sobel focus window side length in pixels.")
    parser.add_argument("--boundaries", type=int, nargs="+", help="Override automatic detection with zero-based stack starts.")
    args = parser.parse_args()

    if args.max_width < 0 or args.block_size < 1 or args.min_interval < 1:
        parser.error("--max-width must be nonnegative and --min-interval and --block-size must be positive.")
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be in (0, 1].")
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error(f"Choose an empty output directory: {args.output}")

    try:
        frames = read_frames(args.video, args.max_width)
    except ValueError as error:
        parser.error(str(error))
    if args.boundaries and (
        args.boundaries != sorted(set(args.boundaries))
        or args.boundaries[0] < 1 or args.boundaries[-1] >= len(frames)
    ):
        parser.error(f"--boundaries must be increasing frame indices in [1, {len(frames) - 1}].")

    frames = [preprocess(frame) for frame in frames]
    grays = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) for frame in frames]
    boundaries = args.boundaries or detect_boundaries(frames, grays, args.threshold, args.min_interval)
    limits = [0, *boundaries, len(frames)]
    args.output.mkdir(parents=True, exist_ok=True)

    stacks = []
    for number, (start, stop) in enumerate(zip(limits[:-1], limits[1:]), start=1):
        image, depth = reconstruct_stack(frames, grays, start, stop, args.block_size)
        success, encoded = cv2.imencode(".png", image)
        if not success:
            raise OSError(f"Could not encode stack {number}.")
        encoded.tofile(args.output / f"stack-{number:02d}-edf.png")
        np.save(args.output / f"stack-{number:02d}-depth.npy", depth)
        stacks.append((image, depth))

    write_point_cloud(args.output / "reconstruction.ply", stacks)
    print(f"Processed {len(frames)} frames in {len(stacks)} focus stacks.")
    print(f"Stack starts (zero-based): {limits[:-1]}")
    print(f"Wrote results to {args.output}")


if __name__ == "__main__":
    main()
