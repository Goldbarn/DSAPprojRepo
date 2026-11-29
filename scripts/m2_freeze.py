"""Freeze the Milestone 2 attack inputs into results/attacks/m2-inputs/, or check that they are unchanged."""

import argparse
import json

from wmark.m2_inputs import MANIFEST_PATH, write_manifest, verify_manifest


def main() -> None:
    parser = argparse.ArgumentParser(prog="m2_freeze", description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the saved manifest instead of writing it")
    args = parser.parse_args()

    if args.check:
        problems = verify_manifest()
        for problem in problems:
            print(problem)
        raise SystemExit(1 if problems else 0)

    if MANIFEST_PATH.exists():
        raise SystemExit(f"{MANIFEST_PATH} exists; the inputs are frozen. Use --check to verify them.")
    manifest = write_manifest()
    print(json.dumps(manifest["eligibility"], indent=1))


if __name__ == "__main__":
    main()
