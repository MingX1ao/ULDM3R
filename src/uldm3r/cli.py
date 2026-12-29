"""Command-line interface for ULDM3R."""

import argparse
from pathlib import Path

from .io import read_frames, write_point_cloud, write_stack
from .reconstruction import detect_boundaries, prepare_frames, reconstruct_stack


def main(argv=None):
    parser = argparse.ArgumentParser(description="Reconstruct microscopy focus stacks from a video.")
    parser.add_argument("video", type=Path)
    parser.add_argument("--output", type=Path, default=Path("outputs/demo"))
    parser.add_argument("--max-width", type=int, default=960, help="Maximum frame width (0 keeps the source size).")
    parser.add_argument("--threshold", type=float, default=0.45, help="Upper bound for the adaptive key-frame threshold.")
    parser.add_argument("--min-interval", type=int, default=5, help="Minimum number of frames per automatic stack.")
    parser.add_argument("--block-size", type=int, default=5, help="Sobel focus window side length in pixels.")
    parser.add_argument("--boundaries", type=int, nargs="+", help="Override automatic detection with zero-based stack starts.")
    args = parser.parse_args(argv)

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

    frames, grays = prepare_frames(frames)
    boundaries = args.boundaries or detect_boundaries(frames, grays, args.threshold, args.min_interval)
    limits = [0, *boundaries, len(frames)]
    args.output.mkdir(parents=True, exist_ok=True)

    stacks = []
    for number, (start, stop) in enumerate(zip(limits[:-1], limits[1:]), start=1):
        image, depth = reconstruct_stack(frames, grays, start, stop, args.block_size)
        write_stack(args.output, number, image, depth)
        stacks.append((image, depth))

    write_point_cloud(args.output / "reconstruction.ply", stacks)
    print(f"Processed {len(frames)} frames in {len(stacks)} focus stacks.")
    print(f"Stack starts (zero-based): {limits[:-1]}")
    print(f"Wrote results to {args.output}")
