# ULDM3R

**Extended Depth-of-Field 3D Reconstruction with a Continuous Optical Zoom Microscope**

Junhao Wang and Tianqi Huang · School of Biomedical Engineering, Shanghai Jiao Tong University

[Paper (English)](docs/paper-en.pdf) · [Poster (English)](docs/poster-en.pdf) · [Sample video (MP4)](assets/shuimian_use.mp4)

![A sample microscopy frame and a colored 3D reconstruction of the filamentous specimen](assets/microscopy-reconstruction.jpg)

*Left: a frame from the sample microscopy video. Right: a Sobel-based reconstruction shown in the conference poster.*

ULDM3R reconstructs overlapping structures in microscopy videos acquired with a continuously variable liquid lens. It combines appearance, motion, and defocus differences between successive frames to identify focus-stack boundaries. Within each stack, a local Sobel focus measure selects the sharpest frame for each region. The selected pixels form an extended-depth-of-field image and a colored 3D point cloud.

## Run the sample

Install Python 3.10 or later, then run the following from the repository root.

```sh
python -m pip install -r requirements.txt
python reconstruct.py assets/shuimian_use.mp4 --output outputs/demo
```

The output directory contains an extended-depth-of-field PNG and a NumPy depth map for each detected stack, plus `reconstruction.ply`, a colored point cloud that can be opened in a PLY viewer. Each map stores zero-based source frame indices and uses `-1` for background. In the point cloud, `x` and `y` are pixel coordinates and `z` is the source frame index. Converting `z` to physical distance requires a focus calibration.

The command processes all frames and limits the width to 960 pixels by default. Use `--max-width 0` for source resolution. To review options for focus windows, key-frame detection, and manually selected stack starts, run `python reconstruct.py --help`.

The command-line demo adapts the original research workflow to the included video. In a test at the default resolution, it reconstructed seven focus stacks from the 62-frame clip. The paper and poster report their respective experimental results.

## Research materials

| Material | English edition | Original |
| --- | --- | --- |
| Paper | [English translation](docs/paper-en.pdf) | [Chinese PDF](docs/paper-original-zh.pdf) |
| Conference poster PO-085 | [English edition](docs/poster-en.pdf) | [Chinese PDF](docs/poster-original-zh.pdf) |
| Microscopy video | [Download MP4](assets/shuimian_use.mp4) | 62 frames at 2592 × 1944 |

## Citation

Junhao Wang and Tianqi Huang. *Extended Depth-of-Field 3D Reconstruction with a Continuous Optical Zoom Microscope*. Poster PO-085, 2025 China Biomedical Engineering Conference & Medical Innovation Summit.
