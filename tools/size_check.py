#!/usr/bin/env python3
"""Check repacked image sizes against the dynamic-partition budget."""

from pathlib import Path
import os
import sys

LIMIT = 8_862_752_768


def main() -> int:
    output_dir = Path(os.environ.get("ONEUI_OUT", Path(__file__).resolve().parent.parent / "out"))
    images = sorted(output_dir.glob("*.img"))
    total = 0
    for image in images:
        size = image.stat().st_size
        total += size
        print(f"{image.name}: {size:,} bytes")
    margin = LIMIT - total
    print(f"Total: {total:,} bytes")
    print(f"Limit: {LIMIT:,} bytes")
    print(f"Margin: {margin:,} bytes")
    return 0 if total <= LIMIT else 1


if __name__ == "__main__":
    sys.exit(main())
