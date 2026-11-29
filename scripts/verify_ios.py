#!/usr/bin/env python3
"""Type-check all iOS Swift 6 files against the iOS Simulator SDK."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "YingYang"


def main() -> int:
    swift_files = sorted(str(p) for p in APP_DIR.rglob("*.swift"))
    if not swift_files:
        print("No Swift files found under YingYang/", file=sys.stderr)
        return 1

    cmd = [
        "xcrun",
        "--sdk",
        "iphonesimulator",
        "swiftc",
        "-typecheck",
        "-Xfrontend",
        "-disable-sandbox",
        "-module-cache-path",
        "/tmp/swift-module-cache",
        "-target",
        "arm64-apple-ios26.0-simulator",
        "-swift-version",
        "6",
        "-default-isolation",
        "MainActor",
        *swift_files,
    ]
    print(f"Type-checking {len(swift_files)} Swift files...")
    proc = subprocess.run(cmd, check=False)
    if proc.returncode != 0:
        return proc.returncode
    print("IOS_TYPECHECK_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
