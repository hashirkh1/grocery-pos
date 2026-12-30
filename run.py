#!/usr/bin/env python3
"""
GroceryPOS - entry point.

How to run:
    python run.py
    python run.py --port 9000
    python run.py --no-browser
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend import config          # noqa: E402
from backend.server import run      # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=config.APP_TITLE)
    parser.add_argument("--host", default=config.HOST, help="Bind address")
    parser.add_argument("--port", type=int, default=config.PORT, help="Port number")
    parser.add_argument("--no-browser", action="store_true",
                        help="Do not open the browser automatically")
    args = parser.parse_args()

    if sys.version_info < (3, 8):
        print("Python 3.8 or newer is required.")
        return 1

    return run(args.host, args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    sys.exit(main())
