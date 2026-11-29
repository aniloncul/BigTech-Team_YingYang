#!/usr/bin/env python3
"""Enforce enterprise Design System boundaries and verify Xcode project integrity."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FEATURES_DIR = ROOT / "YingYang" / "Features"
XCPROJ_PATH = ROOT / "YingYang.xcodeproj" / "project.xcproj"

FORBIDDEN_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("raw Color(...)", re.compile(r"\bColor\s*\(")),
    ("raw UIColor(...)", re.compile(r"\bUIColor\s*\(")),
    ("raw .font(.system(...))", re.compile(r"\.font\s*\(\s*\.system\b")),
    ("raw .cornerRadius(...)", re.compile(r"\.cornerRadius\s*\(")),
    ("raw numeric .padding(<number>)", re.compile(r"\.padding\s*\(\s*(?:\.[a-zA-Z]+\s*,\s*)?\d")),
    ("raw SwiftUI Color.<literal>", re.compile(r"(?<!\w)Color\.(red|blue|green|gray|white|black|orange|yellow|pink|purple|clear)\b")),
]

REQUIRED_SUBFOLDERS = ("Model", "ViewModel", "View", "Components", "Navigation")


def main() -> int:
    errors: list[str] = []

    if not XCPROJ_PATH.exists():
        errors.append(f"Missing Xcode project file: {XCPROJ_PATH}")

    if not FEATURES_DIR.exists():
        errors.append(f"Missing Features directory: {FEATURES_DIR}")
    else:
        for feature_dir in sorted(p for p in FEATURES_DIR.iterdir() if p.is_dir()):
            for sub in REQUIRED_SUBFOLDERS:
                if not (feature_dir / sub).is_dir():
                    errors.append(f"Feature '{feature_dir.name}' missing required subfolder '{sub}/'")

            for swift_file in sorted(feature_dir.rglob("*.swift")):
                content = swift_file.read_text(encoding="utf-8")
                for line_no, line in enumerate(content.splitlines(), start=1):
                    stripped = line.strip()
                    if stripped.startswith("//"):
                        continue
                    for label, pattern in FORBIDDEN_PATTERNS:
                        if pattern.search(line):
                            errors.append(
                                f"{swift_file.relative_to(ROOT)}:{line_no} violates Design System rule ({label}): {stripped}"
                            )

    if errors:
        print("DESIGN_SYSTEM_CHECK_FAILED:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("DESIGN_SYSTEM_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
