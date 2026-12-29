import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np


SAMPLE_VIDEO = Path(__file__).resolve().parents[1] / "assets" / "shuimian_use.mp4"


class ReconstructionCliTest(unittest.TestCase):
    def test_sample_video_writes_depth_maps_and_point_cloud(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "results"
            subprocess.run(
                [
                    sys.executable, "-m", "uldm3r", str(SAMPLE_VIDEO),
                    "--max-width", "96", "--boundaries", "32", "--output", str(output),
                ],
                cwd=directory,
                check=True,
            )

            vertex_count = 0
            for index, (start, stop) in enumerate(((0, 32), (32, 62)), start=1):
                depth = np.load(output / f"stack-{index:02d}-depth.npy")
                self.assertEqual(depth.shape, (72, 96))
                self.assertEqual(depth.min(), -1)
                foreground = depth[depth >= 0]
                self.assertGreater(foreground.size, 0)
                self.assertGreaterEqual(foreground.min(), start)
                self.assertLess(foreground.max(), stop)
                vertex_count += foreground.size
                self.assertGreater((output / f"stack-{index:02d}-edf.png").stat().st_size, 0)

            header, payload = (output / "reconstruction.ply").read_bytes().split(b"end_header\n", 1)
            self.assertIn(f"element vertex {vertex_count}\n".encode("ascii"), header)
            self.assertEqual(len(payload), 15 * vertex_count)
