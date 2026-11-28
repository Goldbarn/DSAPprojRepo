"""Command-line client for the local detector service."""

import argparse
import json
import sys
from pathlib import Path

from wmark.client import ServiceClient


def read_input(path: str | None) -> str:
    return Path(path).read_text(encoding="utf-8") if path else sys.stdin.buffer.read().decode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(prog="service_client")
    parser.add_argument("--server", default="http://127.0.0.1:8765")
    parser.add_argument("--token", required=True)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_detect = sub.add_parser("detect", help="submit a passage for detection")
    p_detect.add_argument("file", nargs="?", help="text file (default: stdin)")

    p_audit = sub.add_parser("audit", help="inspect request metadata")
    p_audit.add_argument("--limit", type=int, default=100)
    p_audit.add_argument("--account", dest="account_id")

    sub.add_parser("health", help="check service availability")
    args = parser.parse_args()

    client = ServiceClient(args.server, args.token)
    if args.cmd == "detect":
        status, response = client.detect(read_input(args.file))
    elif args.cmd == "audit":
        status, response = client.audit(limit=args.limit, account_id=args.account_id)
    else:
        status, response = client.health()

    print(json.dumps(response, ensure_ascii=False, indent=2))
    if status >= 400:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
