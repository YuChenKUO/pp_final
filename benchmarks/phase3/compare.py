#!/usr/bin/env python3
"""Compare Thompson sampling and fixed rotation on the prepared frontier."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from frontier_campaign import main  # noqa: E402

if __name__ == "__main__":
    main("policy")
