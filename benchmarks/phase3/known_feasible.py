#!/usr/bin/env python3
"""Compare Thompson sampling and rotation from the 125 known-feasible starts."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase2.known_feasible import main  # noqa: E402

if __name__ == "__main__":
    main("policy")
