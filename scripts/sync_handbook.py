#!/usr/bin/env python3
"""Sync HardwareGround Partner Handbook (EN + ZH) from GitHub."""

from __future__ import annotations

import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_BASE = "https://raw.githubusercontent.com/InferGround/hardwareground/main/docs/handbook"
FILES = [
    "README.md",
    "01-foundations.md",
    "02-models-architecture.md",
    "03-operators-reference.md",
    "04-abi-verification-and-debugging.md",
]


def main() -> None:
    for lang, subpath in (("en", "en"), ("zh", "")):
        out_dir = ROOT / "content" / "handbook" / lang
        out_dir.mkdir(parents=True, exist_ok=True)
        for fname in FILES:
            url = f"{RAW_BASE}/{subpath}/{fname}" if subpath else f"{RAW_BASE}/{fname}"
            with urllib.request.urlopen(url, timeout=20) as resp:
                data = resp.read()
            (out_dir / fname).write_bytes(data)
            print(f"Synced {lang}/{fname} ({len(data)} bytes)")


if __name__ == "__main__":
    main()
