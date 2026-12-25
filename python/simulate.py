#!/usr/bin/env python3
"""Reproduce the published multi-regime consistent hashing simulation.

Usage:
    python3 simulate.py
    python3 simulate.py --out ../results
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from chlab.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
