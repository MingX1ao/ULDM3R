"""Run ULDM3R directly from a source checkout."""

import sys
from pathlib import Path


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    from uldm3r.cli import main

    main()
