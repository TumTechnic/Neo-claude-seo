#!/usr/bin/env python3
"""Cross-platform Python runner for Neo claude-seo scripts.

Usage:
    python scripts/neo_seo_run.py <script_name.py> [args...]
    python scripts/neo_seo_run.py --list

Resolves <plugin_root>/scripts/<script_name.py> and executes it with the active
Python interpreter (sys.executable), setting PYTHONUTF8=1 and
PYTHONPATH=<plugin_root>/scripts so imports work identically on Windows, macOS,
and Linux.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
PLUGIN_ROOT = SCRIPTS_DIR.parent

ALIASES = {
    "doctor": "seo_preflight.py",
    "preflight": "seo_preflight.py",
}


def _configure_utf8() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _resolve_python() -> str:
    """Prefer a plugin-local or PLUGIN_DATA virtualenv when available."""
    candidates: list[Path] = []
    plugin_data = os.environ.get("PLUGIN_DATA")
    if plugin_data:
        candidates.append(Path(plugin_data) / "venv")
    candidates.append(PLUGIN_ROOT / ".venv")
    rel = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    for venv_dir in candidates:
        py = venv_dir / rel
        if py.is_file():
            return str(py)
    return sys.executable


def _run_setup(full: bool = False) -> int:
    """Create plugin-local .venv and install core (or full) SEO dependencies."""
    venv_dir = PLUGIN_ROOT / ".venv"
    req_file = PLUGIN_ROOT / ("requirements.txt" if full else "requirements-core.txt")
    if not req_file.is_file():
        req_file = PLUGIN_ROOT / "requirements.txt"
    if not req_file.is_file():
        print(f"Error: requirements file not found in {PLUGIN_ROOT}", file=sys.stderr)
        return 2

    uv = shutil.which("uv")
    if uv:
        if not venv_dir.is_dir():
            r = subprocess.run([uv, "venv", str(venv_dir)], cwd=str(PLUGIN_ROOT))
            if r.returncode != 0:
                return int(r.returncode)
        rel = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
        venv_py = venv_dir / rel
        r = subprocess.run([uv, "pip", "install", "--python", str(venv_py), "-r", str(req_file)], cwd=str(PLUGIN_ROOT))
        return int(r.returncode)

    if not venv_dir.is_dir():
        r = subprocess.run([sys.executable, "-m", "venv", str(venv_dir)], cwd=str(PLUGIN_ROOT))
        if r.returncode != 0:
            return int(r.returncode)
    rel = Path("Scripts/python.exe") if os.name == "nt" else Path("bin/python")
    venv_py = venv_dir / rel
    r = subprocess.run([str(venv_py), "-m", "pip", "install", "-r", str(req_file)], cwd=str(PLUGIN_ROOT))
    return int(r.returncode)


def _available_scripts() -> list[str]:
    return sorted(
        p.name
        for p in SCRIPTS_DIR.glob("*.py")
        if p.is_file() and not p.name.startswith("__")
    )


def _resolve_script(name: str) -> Path | None:
    raw = ALIASES.get(name.strip(), name.strip())
    if not raw:
        return None
    if "/" in raw or "\\" in raw or ".." in raw:
        return None
    if not raw.endswith(".py"):
        raw = f"{raw}.py"
    candidate = (SCRIPTS_DIR / raw).resolve()
    try:
        candidate.relative_to(SCRIPTS_DIR.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def main(argv: list[str] | None = None) -> int:
    _configure_utf8()
    args = list(sys.argv[1:] if argv is None else argv)

    if not args or args[0] in ("-h", "--help"):
        print(
            "Neo claude-seo cross-platform script runner\n"
            "Usage:\n"
            "  python scripts/neo_seo_run.py <script_name.py> [args...]\n"
            "  python scripts/neo_seo_run.py --list\n"
            "  python scripts/neo_seo_run.py --setup [--full]\n"
            "  python scripts/neo_seo_run.py doctor --json"
        )
        return 0

    if args[0] == "--setup":
        return _run_setup(full="--full" in args[1:])

    if args[0] == "--list":
        for name in _available_scripts():
            print(name)
        return 0

    script_arg = args[0]
    script_args = args[1:]
    if script_arg == "run" and script_args:
        script_arg = script_args[0]
        script_args = script_args[1:]

    target = _resolve_script(script_arg)
    if target is None:
        print(
            f"Error: SEO script '{script_arg}' not found in {SCRIPTS_DIR}. "
            "Run with --list to see available scripts.",
            file=sys.stderr,
        )
        return 2

    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env.setdefault("PLUGIN_ROOT", str(PLUGIN_ROOT))
    existing_pp = env.get("PYTHONPATH", "")
    scripts_str = str(SCRIPTS_DIR)
    env["PYTHONPATH"] = (
        f"{scripts_str}{os.pathsep}{existing_pp}" if existing_pp else scripts_str
    )

    python_exe = _resolve_python()
    completed = subprocess.run([python_exe, str(target), *script_args], env=env)
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
