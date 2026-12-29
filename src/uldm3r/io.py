"""Video input and reconstruction output."""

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


def write_stack(directory, number, image, depth):
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise OSError(f"Could not encode stack {number}.")
    encoded.tofile(directory / f"stack-{number:02d}-edf.png")
    np.save(directory / f"stack-{number:02d}-depth.npy", depth)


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
