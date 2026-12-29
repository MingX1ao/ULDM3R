# Contributing to ULDM3R

Use Python 3.10 or later. From a checkout, install the package in editable mode and run the test suite.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

For a bug report, include the exact command, your Python and OpenCV versions, and the resulting error or output. Share a small input or use the bundled video when it reproduces the issue.

For a pull request that changes reconstruction results, describe the affected parameters and include the before-and-after output or a quantitative comparison. The included integration test checks that the installed package processes the sample video and writes valid output files.
