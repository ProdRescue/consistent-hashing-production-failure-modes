"""Command line runner for the consistent hashing simulation."""

from __future__ import annotations

import argparse
import os


def main(argv: list[str] | None = None) -> int:
    from .regimes import run_all

    parser = argparse.ArgumentParser(
        description="Run the ProdRescue consistent hashing multi-regime simulation."
    )
    default_out = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "results"))
    parser.add_argument(
        "--out",
        default=default_out,
        help="Directory for results.json and regime CSV files (default: repository results/).",
    )
    args = parser.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    run_all(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
