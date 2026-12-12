#!/usr/bin/env python3
"""Native Antigravity PostToolUse JSON-LD schema validation hook for Neo claude-seo.

Reads Antigravity camelCase PostToolUse JSON on stdin:
    {"toolCall": {"id": "...", "name": "write_file", "args": {"Path": "..."}}, ...}

Validates JSON-LD <script type="application/ld+json"> blocks in HTML/template
files and standalone .jsonld/.json schema files. Reports malformed JSON-LD,
unsafe script-tag breakout sequences, placeholder tokens, and deprecated or
retired Schema.org types to stderr, while ALWAYS outputting `{}` on stdout and
exiting 0 so it never breaks the Antigravity execution loop.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

MAX_STDIN_BYTES = 4 * 1024 * 1024
MAX_FILE_BYTES = 10 * 1024 * 1024

VALID_EXTENSIONS = (
    ".html",
    ".htm",
    ".jsx",
    ".tsx",
    ".vue",
    ".svelte",
    ".php",
    ".ejs",
    ".jsonld",
    ".json",
)

BRACKET_PLACEHOLDERS = (
    "[Business Name]",
    "[City]",
    "[State]",
    "[Phone]",
    "[Address]",
    "[Your",
    "[INSERT",
    "[URL]",
    "[Email]",
)
BARE_PLACEHOLDER_RE = re.compile(r"\b(?:REPLACE(?:_[A-Z0-9]+)*|TO\s+CONFIRM)\b")

_ATTRS_RE = r'(?:"[^"]*"|\'[^\']*\'|[^"\'>])*'
SCRIPT_TAG_RE = re.compile(
    r"<script\b(" + _ATTRS_RE + r")>(.*?)</script(?:[\s/][^>]*)?>",
    re.DOTALL | re.IGNORECASE,
)
UNSAFE_CLOSE_SCRIPT_RE = re.compile(r"</script", re.IGNORECASE)
LD_JSON_TYPE_RE = re.compile(
    r"""(?:^|\s)type\s*=\s*"""
    r"""(?:"application/ld\+json"|'application/ld\+json'|application/ld\+json(?=\s|$))""",
    re.IGNORECASE,
)

SERVER_TEMPLATE_RE = re.compile(r"^(?:<\?(?:php\b|=)|<%)")
COMPONENT_EXPRESSION_RE = re.compile(
    r"^(?:\{\{|\{@html\b|\$\{|\{\s*[A-Za-z_$][\w$.]*)"
)
COMPONENT_EXTENSIONS = (".jsx", ".tsx", ".vue", ".svelte")

SCHEMA_ORG_CONTEXTS = frozenset(
    {
        "https://schema.org",
        "http://schema.org",
        "https://schema.org/",
        "http://schema.org/",
    }
)

DEPRECATED_TYPES = {
    "HowTo": "deprecated September 2023",
    "SpecialAnnouncement": "deprecated July 31, 2025",
    "CourseInfo": "retired June 2025",
    "EstimatedSalary": "retired June 2025",
    "LearningVideo": "retired June 2025",
    "ClaimReview": "retired June 2025; fact-check rich results discontinued",
    "VehicleListing": "retired June 2025; vehicle listing structured data discontinued",
}


def _configure_utf8() -> None:
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _extract_ld_json_blocks(content: str) -> list[str]:
    if "</script" not in content.lower():
        return []
    blocks: list[str] = []
    for attributes, body in SCRIPT_TAG_RE.findall(content):
        if LD_JSON_TYPE_RE.search(attributes):
            blocks.append(body)
    return blocks


def _reject_json_constant(token: str) -> Any:
    raise ValueError(f"Invalid JSON constant: {token}")


def _scan_placeholders(text: str, prefix: str) -> list[str]:
    found: list[str] = []
    lowered = text.lower()
    for p in BRACKET_PLACEHOLDERS:
        if p.lower() in lowered:
            found.append(f"{prefix}: Contains placeholder text: {p}")
    for placeholder in dict.fromkeys(BARE_PLACEHOLDER_RE.findall(text)):
        found.append(f"{prefix}: Contains placeholder text: {placeholder}")
    return found


def _is_template_expression(block: str, filepath: str = "") -> bool:
    if SERVER_TEMPLATE_RE.match(block):
        return True
    if filepath.lower().endswith(COMPONENT_EXTENSIONS):
        return bool(COMPONENT_EXPRESSION_RE.match(block))
    return False


def _is_schema_org_context(value: Any, *, _depth: int = 0, max_depth: int = 64) -> bool:
    if _depth > max_depth:
        return False
    if isinstance(value, str):
        return value in SCHEMA_ORG_CONTEXTS
    if isinstance(value, list):
        return any(
            _is_schema_org_context(item, _depth=_depth + 1, max_depth=max_depth)
            for item in value
        )
    if isinstance(value, dict):
        return _is_schema_org_context(
            value.get("@vocab"), _depth=_depth + 1, max_depth=max_depth
        )
    return False


def _validate_schema_object(
    obj: dict[str, Any],
    block_num: int,
    *,
    inherited_context: bool = False,
    _depth: int = 0,
    max_depth: int = 64,
) -> list[str]:
    errors: list[str] = []
    prefix = f"Block {block_num}"
    if _depth > max_depth:
        return [f"{prefix}: @graph nesting exceeds max depth ({max_depth})"]

    if "@context" not in obj and not inherited_context:
        errors.append(f"{prefix}: Missing @context")
    elif "@context" in obj and not _is_schema_org_context(obj["@context"]):
        errors.append(f"{prefix}: @context should be 'https://schema.org'")

    graph = obj.get("@graph")
    has_graph = isinstance(graph, (dict, list))

    if "@type" not in obj and not has_graph:
        errors.append(f"{prefix}: Missing @type")

    placeholder_scope = {k: v for k, v in obj.items() if k != "@graph"}
    errors.extend(
        _scan_placeholders(json.dumps(placeholder_scope, ensure_ascii=False), prefix)
    )

    raw_type = obj.get("@type")
    schema_types = raw_type if isinstance(raw_type, list) else [raw_type]
    if "@type" in obj and (
        not schema_types
        or any(not isinstance(t, str) or not t.strip() for t in schema_types)
    ):
        errors.append(
            f"{prefix}: @type must be a non-empty string or list of non-empty strings"
        )

    clean_types = list(
        dict.fromkeys(
            t for t in schema_types if isinstance(t, str) and t.strip()
        )
    )
    for st in clean_types:
        if st in DEPRECATED_TYPES:
            errors.append(f"{prefix}: @type '{st}' is {DEPRECATED_TYPES[st]}")

    if "@graph" in obj:
        if not has_graph:
            errors.append(f"{prefix}: @graph must be an object or list")
        else:
            ctx_inherited = inherited_context or "@context" in obj
            members = [graph] if isinstance(graph, dict) else graph
            if isinstance(graph, list) and not members:
                errors.append(f"{prefix}: @graph is empty")
            for idx, item in enumerate(members, 1):
                if not isinstance(item, dict):
                    errors.append(f"{prefix}: @graph member {idx} must be an object")
                    continue
                errors.extend(
                    _validate_schema_object(
                        item,
                        block_num,
                        inherited_context=ctx_inherited,
                        _depth=_depth + 1,
                        max_depth=max_depth,
                    )
                )

    return errors


def validate_jsonld(content: str, filepath: str = "") -> list[str]:
    errors: list[str] = []
    lower_path = filepath.lower()
    if lower_path.endswith(".jsonld"):
        stripped = content.lstrip("\ufeff").strip()
        if not stripped:
            return ["Block 1: Empty .jsonld file"]
        blocks = [stripped]
    elif lower_path.endswith(".json"):
        stripped = content.lstrip("\ufeff").strip()
        if not stripped or ("@context" not in stripped and "schema.org" not in stripped):
            return []
        blocks = [stripped]
    else:
        blocks = _extract_ld_json_blocks(content)

    if not blocks:
        return []

    for i, block in enumerate(blocks, 1):
        block = block.lstrip("\ufeff").strip()
        if _is_template_expression(block, filepath):
            continue
        if UNSAFE_CLOSE_SCRIPT_RE.search(block):
            errors.append(
                f"Block {i}: Unsafe HTML sequence '</script' in JSON-LD (escape as '<\\/script')"
            )
        if "<!--" in block:
            errors.append(
                f"Block {i}: Unsafe HTML sequence '<!--' in JSON-LD (escape as '\\u003c!--')"
            )
        try:
            data = json.loads(block, parse_constant=_reject_json_constant)
        except (json.JSONDecodeError, ValueError, RecursionError) as exc:
            errors.append(f"Block {i}: Invalid JSON; {exc}")
            errors.extend(_scan_placeholders(block, f"Block {i}"))
            continue

        if isinstance(data, list):
            if not data:
                errors.append(f"Block {i}: Empty JSON-LD array")
            for item in data:
                if isinstance(item, dict):
                    errors.extend(_validate_schema_object(item, i))
                else:
                    errors.append(f"Block {i}: JSON-LD list members must be objects")
        elif isinstance(data, dict):
            errors.extend(_validate_schema_object(data, i))
        else:
            errors.append(f"Block {i}: JSON-LD root must be an object or list")

    return errors


def _extract_filepath(event: dict[str, Any]) -> str | None:
    tool_call = event.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict):
            for key in ("Path", "path", "file_path", "TargetFile", "AbsolutePath"):
                val = args.get(key)
                if isinstance(val, str) and val.strip():
                    return val.strip()
    return None


def main() -> int:
    _configure_utf8()
    try:
        raw = sys.stdin.read(MAX_STDIN_BYTES)
        if raw and raw.strip():
            event = json.loads(raw)
            if isinstance(event, dict):
                filepath = _extract_filepath(event)
                if (
                    filepath
                    and filepath.lower().endswith(VALID_EXTENSIONS)
                    and os.path.isfile(filepath)
                    and os.path.getsize(filepath) <= MAX_FILE_BYTES
                ):
                    with open(filepath, "r", encoding="utf-8-sig", errors="replace") as f:
                        content = f.read()
                    issues = validate_jsonld(content, filepath)
                    if issues:
                        print(
                            f"[neo-claude-seo] JSON-LD schema validation issues in {filepath}:",
                            file=sys.stderr,
                        )
                        for issue in issues:
                            print(f"  - {issue}", file=sys.stderr)
    except Exception:
        # Never break the PostToolUse loop on hook errors.
        pass

    print("{}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
