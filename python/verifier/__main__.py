"""`python -m verifier CASE_DIR` writes the case's report as JSON on stdout."""

from __future__ import annotations

import json
import sys

from .engine import run_case


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: python -m verifier CASE_DIR", file=sys.stderr)
        return 2
    print(json.dumps(run_case(argv[1]), separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
