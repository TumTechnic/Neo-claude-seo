#!/usr/bin/env python3
"""Preflight environment diagnostic for Neo claude-seo.

Usage:
    python scripts/seo_preflight.py [--json]

Reports Python version, platform, installed optional packages, and available
bundled SEO scripts without modifying the system.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import platform
import sys
from pathlib import Path
from typing import Any

SCRIPTS_DIR = Path(__file__).resolve().parent

OPTIONAL_PACKAGES = (
    ("beautifulsoup4", "bs4"),
    ("lxml", "lxml"),
    ("requests", "requests"),
    ("playwright", "playwright"),
    ("openpyxl", "openpyxl"),
    ("reportlab", "reportlab"),
)


def _configure_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _check_package(dist_name: str, import_name: str) -> dict[str, Any]:
    installed = False
    version: str | None = None
    try:
        importlib.import_module(import_name)
        installed = True
        try:
            version = importlib.metadata.version(dist_name)
        except importlib.metadata.PackageNotFoundError:
            version = None
    except Exception:
        installed = False
    return {"installed": installed, "version": version}


def collect_preflight() -> dict[str, Any]:
    packages = {
        dist_name: _check_package(dist_name, import_name)
        for dist_name, import_name in OPTIONAL_PACKAGES
    }
    scripts = sorted(
        p.name
        for p in SCRIPTS_DIR.glob("*.py")
        if p.is_file() and not p.name.startswith("__")
    )
    return {
        "plugin": "neo-claude-seo",
        "python_version": platform.python_version(),
        "platform": platform.system(),
        "packages": packages,
        "scripts_count": len(scripts),
        "available_scripts": scripts,
        "ready": True,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_utf8()
    parser = argparse.ArgumentParser(description="Neo claude-seo environment preflight check")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")
    args = parser.parse_args(argv)

    data = collect_preflight()
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(f"Neo claude-seo Preflight (Python {data['python_version']} on {data['platform']})")
        print(f"Available SEO scripts: {data['scripts_count']}")
        print("Optional packages:")
        for pkg, info in data["packages"].items():
            status = f"installed ({info['version']})" if info["installed"] else "not installed"
            print(f"  - {pkg}: {status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
