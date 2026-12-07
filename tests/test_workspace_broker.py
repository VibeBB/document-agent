from __future__ import annotations

import importlib
import io
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest


@pytest.mark.parametrize(
    "selection",
    [
        "valid",
        "other",
        "missing",
        "invalid_type",
        "root",
        "home",
        "parent",
        "registry_parent",
        "configured_parent",
        "malformed",
        "symlink",
        "traversal",
        "unreadable",
    ],
)
def test_mcp_workspace_binding(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    selection: str,
) -> None:
    scripts = Path(__file__).resolve().parents[1] / "plugins/doc/scripts"
    monkeypatch.syspath_prepend(str(scripts))
    module: ModuleType = importlib.import_module("doc_mcp")
    home = tmp_path / "home"
    workspace_parent = tmp_path / "projects"
    project = workspace_parent / "chosen workspace"
    other = workspace_parent / "other"
    registry_parent = home / ".openhands/agent-canvas/workspaces"
    configured_parent = tmp_path / "configured-parent"
    for directory in (project, other, registry_parent, configured_parent):
        directory.mkdir(parents=True)
    alias = workspace_parent / "alias"
    alias.symlink_to(project, target_is_directory=True)
    registry = home / ".openhands/workspaces.json"
    if selection != "unreadable":
        registry.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "workspaceParents": (
                        {"path": str(configured_parent)}
                        if selection == "malformed"
                        else [{"path": str(configured_parent)}]
                    ),
                    "workspaces": [
                        {"path": str(item)}
                        for item in (
                            project,
                            home,
                            workspace_parent,
                            registry_parent,
                            configured_parent,
                            alias,
                            Path("/"),
                        )
                    ],
                }
            ),
            encoding="utf-8",
        )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("OPENHANDS_PROJECT_DIR", str(registry_parent))
    monkeypatch.chdir(registry_parent)
    choices: dict[str, object] = {
        "valid": str(project),
        "other": str(other),
        "invalid_type": 1,
        "root": "/",
        "home": str(home),
        "parent": str(workspace_parent),
        "registry_parent": str(registry_parent),
        "configured_parent": str(configured_parent),
        "malformed": str(project),
        "symlink": str(alias),
        "traversal": f"{project}/../{project.name}",
        "unreadable": str(project),
    }
    args = {} if selection == "missing" else {"workspace": choices[selection]}
    request = {
        "jsonrpc": "2.0",
        "id": 7,
        "method": "tools/call",
        "params": {"name": "doc_records_status", "arguments": args},
    }
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request) + "\n"))
    assert module.serve() == 0
    result = json.loads(capsys.readouterr().out)["result"]
    if selection == "valid":
        assert result["isError"] is False
    else:
        assert result["isError"] is True
        assert result["structuredContent"]["error_type"] == "WorkspaceError"
