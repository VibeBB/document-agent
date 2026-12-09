"""Consistency checks for the doc plugin assets (manifest, frontmatter, links)."""

import importlib.util
import json
import re
from pathlib import Path

import pytest

from conftest import PLUGIN_ROOT, REPO_ROOT

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
FENCE_RE = re.compile(r"(?ms)^(```+|~~~+).*?^\1[ \t]*$")
INLINE_CODE_PATTERN = re.compile(r"(`+)(?:(?!\1).)+?\1", re.S)
AGENT_NAMES = {
    "doc-writer",
    "doc-liaison",
    "doc-review",
    "doc-launch",
    "doc-blind-review",
}
SKILL_NAMES = {
    "doc-craft",
    "doc-lint",
    "doc-inquiry",
    "doc-brief-rules",
    "doc-launch-craft",
    "doc-out-rules",
    "doc-records",
}
COMMAND_NAMES = {"write", "interview", "doctor", "launch"}


def _frontmatter(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    m = FRONTMATTER_RE.match(text)
    assert m, f"{path} has no YAML frontmatter"
    fields: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if re.match(r"^\s", line) or not line.strip():
            continue
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


def _frontmatter_mcp_config(path: Path) -> dict[str, dict[str, str | list[str]]]:
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER_RE.match(text)
    assert match, f"{path} has no YAML frontmatter"

    config: dict[str, dict[str, str | list[str]]] = {}
    server: str | None = None
    field: str | None = None
    in_mcp_config = False
    for line in match.group(1).splitlines():
        if not in_mcp_config:
            in_mcp_config = line == "mcp_config:"
            continue
        if not line or not line[0].isspace():
            break
        indent = len(line) - len(line.lstrip())
        value = line.strip()
        if indent == 2:
            assert value.endswith(":")
            server_name = value[:-1]
            server = server_name
            config[server_name] = {}
            field = None
        elif indent == 4:
            assert server is not None
            server_name = server
            key, separator, raw_value = value.partition(":")
            assert separator
            if raw_value.strip():
                config[server_name][key] = raw_value.strip()
                field = None
            else:
                config[server_name][key] = []
                field = key
        elif indent == 6:
            assert server is not None and field is not None
            server_name = server
            field_name = field
            assert value.startswith("- ")
            items = config[server_name][field_name]
            assert isinstance(items, list)
            item = value[2:].strip()
            if item.startswith("'") and item.endswith("'"):
                item = item[1:-1].replace("''", "'")
            items.append(item)
        else:
            raise AssertionError(f"unexpected mcp_config indentation in {path}: {line}")
    assert config, f"{path} has no mcp_config"
    return config


def test_plugin_json() -> None:
    manifest = json.loads(
        (PLUGIN_ROOT / ".plugin" / "plugin.json").read_text(encoding="utf-8")
    )
    for key in ("name", "version", "description", "author", "license"):
        assert manifest.get(key), f"plugin.json missing {key}"
    assert manifest["name"] == "doc"
    assert manifest["license"] == "BSD-3-Clause"
    assert manifest["entry_command"] in COMMAND_NAMES


def test_agent_files() -> None:
    names: set[str] = set()
    for path in sorted(PLUGIN_ROOT.glob("agents/*.md")):
        fm = _frontmatter(path)
        assert fm.get("name") == path.stem
        assert "<example>" in fm.get("description", "")
        assert fm.get("model") in {"vibebb-author", "vibebb-review"}
        names.add(fm["name"])
    assert names == AGENT_NAMES


def test_review_agent_is_read_only() -> None:
    text = (PLUGIN_ROOT / "agents" / "doc-review.md").read_text(encoding="utf-8")
    head = FRONTMATTER_RE.match(text)
    assert head
    assert "  - file_editor\n" in head.group(1).split("hooks:")[0]
    normalized = " ".join(text.split())
    assert (
        "Read-only for documents: you run read commands (`cat`, `ls`, "
        "`git --no-pager diff`, the linter with `--no-write`) and use "
        "`file_editor` only with `view`. You may call "
        "`doc_view_figure` and write only `doc_record_vision_review`, "
        "`doc_record_impression`, `doc_record_read` and "
        "`doc_record_song_receipt`." in normalized
    )
    assert _frontmatter(PLUGIN_ROOT / "agents" / "doc-review.md")["model"] == (
        "vibebb-review"
    )


def test_skill_files() -> None:
    names: set[str] = set()
    for path in sorted(PLUGIN_ROOT.glob("skills/*/SKILL.md")):
        fm = _frontmatter(path)
        assert fm.get("name") == path.parent.name
        assert fm.get("description")
        names.add(fm["name"])
    assert names == SKILL_NAMES


def test_brief_rule_is_path_triggered() -> None:
    head = (PLUGIN_ROOT / "skills" / "doc-brief-rules" / "SKILL.md").read_text(
        encoding="utf-8"
    )[:600]
    assert "paths:" in head
    assert "triggers:" not in head


def test_out_rule_is_path_triggered() -> None:
    head = (PLUGIN_ROOT / "skills" / "doc-out-rules" / "SKILL.md").read_text(
        encoding="utf-8"
    )[:600]
    assert ' "**/out/**"' in head
    assert "paths:" in head
    assert "triggers:" not in head


def test_command_files() -> None:
    names = {p.stem for p in PLUGIN_ROOT.glob("commands/*.md")}
    assert names == COMMAND_NAMES
    for name in names:
        assert _frontmatter(PLUGIN_ROOT / "commands" / f"{name}.md").get("description")


def test_write_command_contract_lines() -> None:
    text = (PLUGIN_ROOT / "commands" / "write.md").read_text(encoding="utf-8")
    for expected in (
        'subagent_type="doc-liaison"',
        'subagent_type="doc-writer"',
        "Path: task sub-agent",
        "Path: fallback (no task)",
        "/doc:interview",
        "without a tool call",
        "Resume:",
        "--no-write",
        "Open questions:",
    ):
        assert expected in text, expected


def test_sister_liaison_v2_guidance() -> None:
    liaison = (PLUGIN_ROOT / "agents" / "doc-liaison.md").read_text(encoding="utf-8")
    for expected in (
        "At the start of each run",
        "doc_ux_inbox",
        "doc_ux_respond",
        "do not claim completion for stale",
        "deterministic doc linter already passed",
    ):
        assert expected in liaison, expected
    for command in ("write", "launch"):
        text = (PLUGIN_ROOT / "commands" / f"{command}.md").read_text(encoding="utf-8")
        assert "doc_ux_inbox" in text
    doctor = (PLUGIN_ROOT / "commands" / "doctor.md").read_text(encoding="utf-8")
    assert "liaison inbox counts" in doctor


def test_interview_command_ends_turn_and_records_verbatim() -> None:
    text = (PLUGIN_ROOT / "commands" / "interview.md").read_text(encoding="utf-8")
    for expected in ("without a tool call", "verbatim", "interview.md", "skip"):
        assert expected in text, expected


def test_agents_name_their_stage_files() -> None:
    writer = (PLUGIN_ROOT / "agents" / "doc-writer.md").read_text(encoding="utf-8")
    for expected in ("doc-brief.json", "outline.md", "review.md", "--brief-only"):
        assert expected in writer, expected
    liaison = (PLUGIN_ROOT / "agents" / "doc-liaison.md").read_text(encoding="utf-8")
    for expected in ("survey.md", "inquiries.md", "to: user"):
        assert expected in liaison, expected


def test_inquiry_skill_covers_every_sister() -> None:
    text = (PLUGIN_ROOT / "skills" / "doc-inquiry" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    for sister in (
        "bard",
        "circuit",
        "dashboard",
        "firmware",
        "fpga",
        "mech",
        "prodeng",
        "sim",
        "ux",
        "wire",
        "user",
    ):
        assert f"| {sister} |" in text, sister


def test_hooks_json_matches_agent_frontmatter() -> None:
    hooks = json.loads((PLUGIN_ROOT / "hooks" / "hooks.json").read_text("utf-8"))
    pre = {h["name"]: h["command"] for g in hooks["pre_tool_use"] for h in g["hooks"]}
    post = {h["name"]: h["command"] for g in hooks["post_tool_use"] for h in g["hooks"]}
    require_start = next(
        h["command"]
        for group in hooks["session_start"]
        for h in group["hooks"]
        if h["name"] == "require-records"
    )
    require_stop = next(
        h["command"]
        for group in hooks["stop"]
        for h in group["hooks"]
        if h["name"] == "require-records"
    )
    for path in PLUGIN_ROOT.glob("agents/*.md"):
        text = path.read_text(encoding="utf-8")
        for command in (*pre.values(), *post.values()):
            assert f"command: '{command}'" in text, path.name
        delegated_start = require_start.removesuffix("session-start") + "record-context"
        assert f"command: '{delegated_start}'" in text, path.name
        if path.stem == "doc-blind-review":
            assert "\n  stop:\n" not in text
        else:
            assert f"command: '{require_stop}'" in text, path.name
    review = (PLUGIN_ROOT / "agents" / "doc-review.md").read_text(encoding="utf-8")
    assert "  - file_editor\n" in review


def test_mcp_server_config_is_shared_by_every_agent() -> None:
    config = json.loads((PLUGIN_ROOT / ".mcp.json").read_text(encoding="utf-8"))
    servers = config["mcpServers"]
    assert set(servers) == {"doc"}
    server = servers["doc"]
    shell_command = server["args"][1]
    legacy = {**server, "args": ["-c", shell_command.replace(' "$1"', "", 1)]}
    for path in PLUGIN_ROOT.glob("agents/*.md"):
        assert _frontmatter_mcp_config(path) == {"doc": legacy}, path.name
    assert shell_command.endswith('doc_tool.py" mcp_server')


def _markdown_files() -> list[Path]:
    files = set(REPO_ROOT.glob("*.md"))
    files.update((REPO_ROOT / "docs").rglob("*.md"))
    files.update(PLUGIN_ROOT.rglob("*.md"))
    return sorted(p for p in files if p.is_file())


@pytest.mark.parametrize("path", _markdown_files(), ids=lambda p: p.name)
def test_relative_links_resolve(path: Path) -> None:
    text = FENCE_RE.sub("", path.read_text(encoding="utf-8"))
    text = INLINE_CODE_PATTERN.sub("", text)
    for target in LINK_RE.findall(text):
        if "://" in target or target.startswith("#") or target.startswith("mailto:"):
            continue
        target = target.split("#", 1)[0].split("?", 1)[0]
        if not target or target.startswith("<"):
            continue
        resolved = (path.parent / target).resolve()
        assert resolved.exists(), f"{path}: broken link {target}"


def test_sdk_plugin_load() -> None:
    pytest.importorskip("openhands.sdk.plugin")
    spec = importlib.util.spec_from_file_location(
        "check_plugin_load", REPO_ROOT / "scripts" / "check_plugin_load.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    reasons = module.check_plugin(PLUGIN_ROOT)
    assert reasons == [], reasons
