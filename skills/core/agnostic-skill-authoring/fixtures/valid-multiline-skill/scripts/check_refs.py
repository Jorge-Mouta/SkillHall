#!/usr/bin/env python3
import argparse

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--strict", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.parse_args()
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
