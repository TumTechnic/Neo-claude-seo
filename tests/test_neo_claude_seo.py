#!/usr/bin/env python3
"""Verification test suite for Neo claude-seo native Antigravity plugin."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]

ALLOWED_PLUGIN_JSON_KEYS = {
    "name",
    "displayName",
    "version",
    "description",
    "disabled",
    "suggestedPrompts",
    "author",
    "repository",
    "homepage",
}

NATIVE_AGENT_TOOLS = {
    "read_file",
    "edit_file",
    "write_file",
    "run_command",
    "manage_task",
    "search_web",
}

BUILTIN_AGENT_NAMES = {"self", "browser", "research", "deepagent", "review-agent"}


def _parse_simple_frontmatter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n?(.*)$", text, re.S)
    if not m:
        raise AssertionError("Missing YAML frontmatter")
    raw_fm, body = m.group(1), m.group(2)
    data: dict = {}
    lines = raw_fm.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.startswith("#"):
            i += 1
            continue
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            k = k.strip()
            v = v.strip()
            if v == "":
                items = []
                i += 1
                while i < len(lines) and (lines[i].startswith("  ") or not lines[i].strip()):
                    stripped = lines[i].strip()
                    if stripped.startswith("- "):
                        items.append(stripped[2:].strip())
                    i += 1
                data[k] = items
                continue
            if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                v = v[1:-1]
            elif v == "true":
                v = True
            elif v == "false":
                v = False
            data[k] = v
        i += 1
    return data, body


def _run_hook_via_shell(command: str, stdin_payload: str) -> subprocess.CompletedProcess:
    if os.name == "nt":
        cmd = ["cmd", "/c", command]
    else:
        cmd = ["sh", "-c", command]
    return subprocess.run(
        cmd,
        cwd=str(PLUGIN_ROOT),
        input=stdin_payload,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
    )


class TestNeoClaudeSeoPlugin(unittest.TestCase):
    def test_plugin_json_strict_schema(self) -> None:
        pj_path = PLUGIN_ROOT / "plugin.json"
        self.assertTrue(pj_path.is_file(), "plugin.json must exist at plugin root")
        data = json.loads(pj_path.read_text(encoding="utf-8"))
        self.assertEqual(set(data.keys()), ALLOWED_PLUGIN_JSON_KEYS)
        self.assertEqual(data["name"], "neo-claude-seo")
        self.assertEqual(data["displayName"], "Neo claude-seo")
        self.assertEqual(data["version"], "1.0.0")
        self.assertIs(data["disabled"], True)
        self.assertIsInstance(data["suggestedPrompts"], list)
        self.assertEqual(len(data["suggestedPrompts"]), 3)

    def test_all_29_skills_frontmatter_and_cleanliness(self) -> None:
        skill_dirs = sorted(p for p in (PLUGIN_ROOT / "skills").iterdir() if p.is_dir())
        self.assertEqual(len(skill_dirs), 29, f"Expected 29 skills, found {len(skill_dirs)}")

        for sdir in skill_dirs:
            skill_md = sdir / "SKILL.md"
            self.assertTrue(skill_md.is_file(), f"Missing SKILL.md in {sdir.name}")
            content = skill_md.read_text(encoding="utf-8")
            fm, _ = _parse_simple_frontmatter(content)
            self.assertEqual(fm.get("name"), sdir.name, f"Skill name mismatch in {sdir.name}")
            desc = fm.get("description", "")
            self.assertTrue(isinstance(desc, str) and len(desc.strip()) > 10, f"Empty description in {sdir.name}")

        for md in (PLUGIN_ROOT / "skills").rglob("*.md"):
            txt = md.read_text(encoding="utf-8")
            self.assertNotIn("CLAUDE_PLUGIN_ROOT", txt, f"Found CLAUDE_PLUGIN_ROOT in {md}")

    def test_all_20_agents_frontmatter_and_tools(self) -> None:
        agent_files = sorted((PLUGIN_ROOT / "agents").glob("*.md"))
        self.assertEqual(len(agent_files), 20, f"Expected 20 agents, found {len(agent_files)}")

        for af in agent_files:
            txt = af.read_text(encoding="utf-8")
            fm, _ = _parse_simple_frontmatter(txt)
            self.assertEqual(fm.get("name"), af.stem, f"Agent name mismatch in {af.name}")
            self.assertNotIn(af.stem, BUILTIN_AGENT_NAMES)
            self.assertIs(fm.get("subagent"), True, f"subagent must be true in {af.name}")
            self.assertIs(fm.get("mainAgent"), False, f"mainAgent must be false in {af.name}")
            for forbidden in ("model", "maxTurns", "color"):
                self.assertNotIn(forbidden, fm, f"Forbidden frontmatter key {forbidden} in {af.name}")
            tools = fm.get("tools", [])
            self.assertIsInstance(tools, list)
            self.assertTrue(len(tools) >= 1, f"Empty tools list in {af.name}")
            for t in tools:
                self.assertIn(t, NATIVE_AGENT_TOOLS, f"Non-native tool '{t}' in {af.name}")
            self.assertNotIn("CLAUDE_PLUGIN_ROOT", txt, f"Found CLAUDE_PLUGIN_ROOT in {af.name}")

    def test_rules_agents_md(self) -> None:
        rules_path = PLUGIN_ROOT / "rules" / "AGENTS.md"
        self.assertTrue(rules_path.is_file(), "rules/AGENTS.md must exist")
        raw = rules_path.read_bytes()
        self.assertLess(len(raw), 4096, f"rules/AGENTS.md must be < 4KB, got {len(raw)} bytes")
        text = raw.decode("utf-8")
        self.assertFalse(text.lstrip().startswith("---"), "rules/AGENTS.md must not contain YAML frontmatter")

    def test_hooks_json_at_root(self) -> None:
        root_hooks = PLUGIN_ROOT / "hooks.json"
        self.assertTrue(root_hooks.is_file(), "hooks.json must be at plugin root")
        self.assertFalse((PLUGIN_ROOT / "hooks" / "hooks.json").exists(), "hooks/hooks.json must not exist")
        data = json.loads(root_hooks.read_text(encoding="utf-8"))
        self.assertIn("neo-seo-pretool-guard", data)
        self.assertIn("neo-seo-schema-validator", data)
        self.assertIn("PreToolUse", data["neo-seo-pretool-guard"])
        self.assertIn("PostToolUse", data["neo-seo-schema-validator"])

    def test_pretool_guard_hook_live(self) -> None:
        cmd = "python scripts/neo_pretool_guard.py"

        # 1. Blocks .env
        res = _run_hook_via_shell(
            cmd,
            json.dumps({"toolCall": {"id": "1", "name": "read_file", "args": {"Path": "C:/project/.env"}}}),
        )
        self.assertEqual(res.returncode, 0)
        out = json.loads(res.stdout)
        self.assertEqual(out["decision"], "deny")

        # 2. Blocks .shopify-env and .pem
        for secret_path in ("C:/store/.shopify-env", "C:/keys/server.pem", "~/.config/claude-seo/google.json"):
            res = _run_hook_via_shell(
                cmd,
                json.dumps({"toolCall": {"id": "2", "name": "read_file", "args": {"Path": secret_path}}}),
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout)["decision"], "deny", f"Should deny {secret_path}")

        # 3. Allows normal files and .env.example
        for safe_path in ("C:/project/index.html", "C:/project/.env.example"):
            res = _run_hook_via_shell(
                cmd,
                json.dumps({"toolCall": {"id": "3", "name": "read_file", "args": {"Path": safe_path}}}),
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout)["decision"], "allow", f"Should allow {safe_path}")

        # 4. Gates sensitive run_command env var with force_ask
        res = _run_hook_via_shell(
            cmd,
            json.dumps(
                {
                    "toolCall": {
                        "id": "4",
                        "name": "run_command",
                        "args": {"CommandLine": "echo $DATAFORSEO_PASSWORD"},
                    }
                }
            ),
        )
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout)["decision"], "force_ask")

        # 5. Fail-safe on malformed stdin
        res = _run_hook_via_shell(cmd, "{not valid json!!!")
        self.assertEqual(res.returncode, 0)
        self.assertEqual(json.loads(res.stdout)["decision"], "allow")

    def test_validate_schema_hook_live(self) -> None:
        cmd = "python scripts/neo_validate_schema_hook.py"

        with tempfile.TemporaryDirectory() as tmpdir:
            bad_html = Path(tmpdir) / "bad.html"
            bad_html.write_text(
                """<!doctype html>
<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "HowTo", "name": "Legacy"}
</script>
<script type="application/ld+json">
{"@context": "https://schema.org", "broken": [
</script>
</head><body></body></html>
""",
                encoding="utf-8",
            )
            res = _run_hook_via_shell(
                cmd,
                json.dumps({"toolCall": {"id": "10", "name": "write_file", "args": {"Path": str(bad_html)}}}),
            )
            self.assertEqual(res.returncode, 0)
            self.assertEqual(json.loads(res.stdout), {})
            self.assertIn("HowTo", res.stderr)
            self.assertIn("Invalid JSON", res.stderr)

            good_html = Path(tmpdir) / "good.html"
            good_html.write_text(
                """<!doctype html>
<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@type": "Organization", "name": "Acme Corp", "url": "https://acme.example"}
</script>
</head><body></body></html>
""",
                encoding="utf-8",
            )
            res_ok = _run_hook_via_shell(
                cmd,
                json.dumps({"toolCall": {"id": "11", "name": "edit_file", "args": {"Path": str(good_html)}}}),
            )
            self.assertEqual(res_ok.returncode, 0)
            self.assertEqual(json.loads(res_ok.stdout), {})
            self.assertEqual(res_ok.stderr.strip(), "")

            # Fail-safe on malformed stdin
            res_bad_in = _run_hook_via_shell(cmd, "<<<bad>>>")
            self.assertEqual(res_bad_in.returncode, 0)
            self.assertEqual(json.loads(res_bad_in.stdout), {})

    def test_preflight_and_neo_seo_run_deterministic_script(self) -> None:
        # 1. seo_preflight.py --json
        pre = subprocess.run(
            [sys.executable, str(PLUGIN_ROOT / "scripts" / "seo_preflight.py"), "--json"],
            cwd=str(PLUGIN_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(pre.returncode, 0, pre.stderr)
        pre_data = json.loads(pre.stdout)
        self.assertEqual(pre_data["plugin"], "neo-claude-seo")
        self.assertIn("python_version", pre_data)
        self.assertIn("packages", pre_data)
        self.assertGreaterEqual(pre_data["scripts_count"], 70)

        # 2. neo_seo_run.py executing real schema_generate.py (stdlib deterministic generator)
        gen = subprocess.run(
            [
                sys.executable,
                str(PLUGIN_ROOT / "scripts" / "neo_seo_run.py"),
                "schema_generate.py",
                "profile",
                "--name",
                "Jane Doe",
                "--url",
                "https://example.com/authors/jane-doe",
                "--job-title",
                "Technical SEO Lead",
                "--works-for",
                "Acme Corp",
            ],
            cwd=str(PLUGIN_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=20,
        )
        self.assertEqual(gen.returncode, 0, f"schema_generate.py failed: {gen.stderr}")
        schema_obj = json.loads(gen.stdout)
        self.assertEqual(schema_obj.get("@context"), "https://schema.org")
        self.assertEqual(schema_obj.get("@type"), "ProfilePage")

        # 3. Verify generated JSON-LD inside a temp HTML fixture passes PostToolUse schema hook
        with tempfile.TemporaryDirectory() as tmpdir:
            sample_html = Path(tmpdir) / "sample.html"
            sample_html.write_text(
                f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Jane Doe — Technical SEO Lead</title>
  <script type="application/ld+json">
{gen.stdout}
  </script>
</head>
<body><h1>Jane Doe</h1></body>
</html>
""",
                encoding="utf-8",
            )
            hook_res = _run_hook_via_shell(
                "python scripts/neo_validate_schema_hook.py",
                json.dumps({"toolCall": {"id": "12", "name": "write_file", "args": {"Path": str(sample_html)}}}),
            )
            self.assertEqual(hook_res.returncode, 0)
            self.assertEqual(json.loads(hook_res.stdout), {})
            self.assertEqual(hook_res.stderr.strip(), "")

            # If beautifulsoup4 is installed, also run page_checks.py against the temp HTML fixture
            if pre_data["packages"]["beautifulsoup4"]["installed"]:
                pc = subprocess.run(
                    [
                        sys.executable,
                        str(PLUGIN_ROOT / "scripts" / "neo_seo_run.py"),
                        "page_checks.py",
                        "--file",
                        str(sample_html),
                        "--base-url",
                        "https://example.com/authors/jane-doe",
                        "--json",
                    ],
                    cwd=str(PLUGIN_ROOT),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=20,
                )
                self.assertEqual(pc.returncode, 0, f"page_checks.py failed: {pc.stderr}")
                self.assertIsInstance(json.loads(pc.stdout), dict)


if __name__ == "__main__":
    unittest.main()
