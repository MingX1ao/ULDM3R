"""Focus-stack detection and Sobel depth reconstruction."""

import cv2
import numpy as np


def prepare_frames(frames):
    """Denoise the frames, mask the background, and derive grayscale frames."""
    foreground_frames = [preprocess(frame) for frame in frames]
    grays = [cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32) for frame in foreground_frames]
    return foreground_frames, grays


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
