#!/usr/bin/env python3
"""Native Antigravity PreToolUse security guard for Neo claude-seo.

Reads Antigravity camelCase PreToolUse JSON on stdin:
    {"toolCall": {"id": "...", "name": "read_file", "args": {...}}, ...}

Outputs Antigravity PreToolUse decision JSON on stdout:
    {"decision": "allow"}
    {"decision": "deny", "reason": "..."}
    {"decision": "force_ask", "reason": "..."}

Enforces credential-store isolation (blocking direct reads/edits of .env,
.shopify-env, private keys, Google/DataForSEO credential stores, and
~/.config/claude-seo/*) and guards dangerous run_command patterns.
UTF-8 safe on Windows/macOS/Linux; fail-safe on malformed stdin.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

MAX_STDIN_BYTES = 4 * 1024 * 1024

FILE_TOOLS = frozenset({"read_file", "write_file", "edit_file"})

SAFE_ENV_TEMPLATES = frozenset(
    {
        ".env.example",
        ".env.sample",
        ".env.template",
        ".env.dist",
        ".env.schema",
    }
)

SENSITIVE_EXTENSIONS = (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")

SENSITIVE_BASENAME_RE = re.compile(
    r"^(?:"
    r"\.env(?:\..+)?"
    r"|\.shopify-env"
    r"|credentials\.json"
    r"|client_secret.*\.json"
    r"|service[-_]?account.*\.json"
    r"|google[-_]?credentials.*\.json"
    r"|dataforseo[-_]?(?:creds|credentials|secrets?)\.(?:json|ya?ml|env|txt)"
    r"|token\.json"
    r"|id_rsa(?:\.pub)?"
    r"|id_ed25519(?:\.pub)?"
    r")$",
    re.IGNORECASE,
)

DANGEROUS_CMD_PATTERNS = (
    (
        re.compile(r"\brm\s+-[rRfF]{2,}\s+/(?:\s|$|\*)"),
        "Destructive root filesystem deletion command blocked by Neo claude-seo guard.",
    ),
    (
        re.compile(
            r"(?:cat|type|Get-Content|gc|more|less|head|tail)\s+[^\n|;]*?(?:\.shopify-env|\.config[\\/]+claude-seo|(?:^|[\s\"'\\/])\.env(?:\.local|\.production|\.prod)?(?:[\s\"';|]|$))",
            re.IGNORECASE,
        ),
        "Direct shell reading of credential files (.env / .shopify-env / ~/.config/claude-seo) is blocked.",
    ),
    (
        re.compile(
            r"(?:curl|wget|Invoke-WebRequest|iwr)\s+[^\n]*(?:\.env|\.shopify-env|\.pem|\.key)",
            re.IGNORECASE,
        ),
        "Potential credential exfiltration via network command is blocked.",
    ),
)

ASK_CMD_PATTERNS = (
    (
        re.compile(r"\b(?:DATAFORSEO_PASSWORD|GOOGLE_APPLICATION_CREDENTIALS|SHOPIFY_ENV)\b"),
        "Command references sensitive SEO API credential environment variables; confirm before running.",
    ),
)


def _configure_utf8() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _emit(decision: str, reason: str | None = None) -> int:
    payload: dict[str, Any] = {"decision": decision}
    if reason:
        payload["reason"] = reason
    print(json.dumps(payload, ensure_ascii=False))
    return 0


def _norm_compare(path_str: str) -> str:
    normalized = os.path.normcase(os.path.normpath(path_str))
    return normalized.lower() if sys.platform == "darwin" else normalized


def _strip_ntfs_ads_and_trailing(path_str: str) -> str:
    parent, base = os.path.split(path_str)
    if not base:
        return path_str
    cleaned = base.split(":", 1)[0].rstrip(". ")
    return os.path.join(parent, cleaned) if parent else cleaned


def _is_within(candidate: str, directory: str) -> bool:
    cand = _norm_compare(candidate)
    base = _norm_compare(directory)
    if cand == base:
        return True
    if not base.endswith(os.sep):
        base += os.sep
    return cand.startswith(base)


def _protected_dirs() -> list[str]:
    dirs: list[str] = []
    home = os.path.expanduser("~")
    if home:
        for base in (os.path.abspath(home), os.path.realpath(home)):
            cfg = os.path.join(base, ".config", "claude-seo")
            dirs.append(os.path.normpath(os.path.abspath(cfg)))
            dirs.append(os.path.realpath(cfg))
    for env_name in ("CLAUDE_SEO_PROFILE_DIR", "CLAUDE_SEO_CONFIG_DIR"):
        raw = os.environ.get(env_name, "").strip()
        if raw:
            expanded = os.path.expanduser(raw)
            dirs.append(os.path.normpath(os.path.abspath(expanded)))
            dirs.append(os.path.realpath(expanded))
    return list(dict.fromkeys(dirs))


def _check_file_path(tool_name: str, raw_path: str) -> tuple[str, str]:
    expanded = os.path.expanduser(raw_path.strip())
    cleaned = _strip_ntfs_ads_and_trailing(expanded)
    candidates = list(
        dict.fromkeys(
            [
                os.path.normpath(os.path.abspath(expanded)),
                os.path.realpath(expanded),
                os.path.normpath(os.path.abspath(cleaned)),
                os.path.realpath(cleaned),
            ]
        )
    )

    pdirs = _protected_dirs()
    for cand in candidates:
        base = os.path.basename(cand)
        cleaned_base = base.split(":", 1)[0].rstrip(". ").lower()

        if cleaned_base in SAFE_ENV_TEMPLATES:
            continue

        if cleaned_base == ".shopify-env":
            return (
                "deny",
                f"Blocked {tool_name} access to '{raw_path}': .shopify-env contains Shopify credentials.",
            )

        if any(cleaned_base.endswith(ext) for ext in SENSITIVE_EXTENSIONS):
            return (
                "deny",
                f"Blocked {tool_name} access to '{raw_path}': private key / certificate files are protected.",
            )

        if SENSITIVE_BASENAME_RE.match(cleaned_base):
            return (
                "deny",
                f"Blocked {tool_name} access to '{raw_path}': sensitive credential/secret file is protected by Neo claude-seo.",
            )

        for pdir in pdirs:
            if _is_within(cand, pdir):
                return (
                    "deny",
                    f"Blocked {tool_name} access to '{raw_path}': ~/.config/claude-seo credential store is isolated.",
                )

    return "allow", ""


def evaluate_event(event: dict[str, Any]) -> tuple[str, str]:
    tool_call = event.get("toolCall")
    if not isinstance(tool_call, dict):
        return "allow", ""

    tool_name = str(tool_call.get("name") or "").strip()
    args = tool_call.get("args")
    if not isinstance(args, dict):
        return "allow", ""

    if tool_name in FILE_TOOLS:
        for key in ("Path", "path", "file_path", "TargetFile", "AbsolutePath"):
            val = args.get(key)
            if isinstance(val, str) and val.strip():
                decision, reason = _check_file_path(tool_name, val)
                if decision != "allow":
                    return decision, reason
        return "allow", ""

    if tool_name == "run_command":
        cmd = args.get("CommandLine") or args.get("command") or ""
        if not isinstance(cmd, str) or not cmd.strip():
            return "allow", ""
        for pattern, reason in DANGEROUS_CMD_PATTERNS:
            if pattern.search(cmd):
                return "deny", reason
        for pattern, reason in ASK_CMD_PATTERNS:
            if pattern.search(cmd):
                return "force_ask", reason
        return "allow", ""

    return "allow", ""


def main() -> int:
    _configure_utf8()
    try:
        raw = sys.stdin.read(MAX_STDIN_BYTES)
        if not raw or not raw.strip():
            return _emit("allow")
        event = json.loads(raw)
        if not isinstance(event, dict):
            return _emit("allow")
    except Exception:
        # Fail-safe on malformed stdin so the agent loop is never broken.
        return _emit("allow")

    decision, reason = evaluate_event(event)
    return _emit(decision, reason)


if __name__ == "__main__":
    raise SystemExit(main())
