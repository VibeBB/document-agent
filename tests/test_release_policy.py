"""Exercise the release gate without calling GitHub."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".github/scripts/validate_release.sh"
POLICY = {
    "can_admins_bypass": False,
    "deployment_branch_policy": {
        "protected_branches": False,
        "custom_branch_policies": True,
    },
    "protection_rules": [{"type": "required_reviewers", "reviewers": [{"id": 1}]}],
}
TAG = {"type": "tag", "name": "v*"}


@pytest.fixture
def gate(tmp_path: Path) -> dict[str, str]:
    gh = tmp_path / "gh"
    gh.write_text(
        '#!/bin/sh\ncase "$*" in\n'
        '*deployment-branch-policies*) printf "%s\\n" "$PAGES"; '
        'exit "${PAGE_STATUS:-0}" ;;\n'
        '*) printf "%s\\n" "$POLICY" ;;\nesac\n',
        encoding="utf-8",
    )
    gh.chmod(0o755)
    env = {
        key: val
        for key, val in os.environ.items()
        if key != "BASH_ENV" and not key.startswith("BASH_FUNC_")
    }
    env.update(
        POLICY=json.dumps(POLICY),
        PAGES=json.dumps([{"branch_policies": [TAG]}]),
        PATH=f"{tmp_path}:{env['PATH']}",
        GITHUB_REPOSITORY="fixture/repo",
    )
    return env


@pytest.mark.parametrize(
    ("changes", "ok"),
    [
        ({}, True),
        ({"POLICY": json.dumps(POLICY | {"can_admins_bypass": True})}, False),
        (
            {
                "POLICY": json.dumps(
                    {k: v for k, v in POLICY.items() if k != "can_admins_bypass"}
                )
            },
            False,
        ),
        ({"POLICY": json.dumps(POLICY | {"protection_rules": []})}, False),
        (
            {
                "PAGES": json.dumps(
                    [
                        {"branch_policies": [TAG]},
                        {"branch_policies": [{"type": "branch", "name": "main"}]},
                    ]
                )
            },
            False,
        ),
        ({"PAGES": json.dumps([{"branch_policies": []}])}, False),
        ({"PAGES": "invalid json"}, False),
        ({"PAGE_STATUS": "1"}, False),
    ],
)
def test_production_policy(
    gate: dict[str, str], changes: dict[str, str], ok: bool
) -> None:
    result = subprocess.run(
        ["bash", str(SCRIPT), "--environment-only"],
        env=gate | changes,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (result.returncode == 0) is ok, result.stderr


def test_release_tag_and_main_ancestry(tmp_path: Path, gate: dict[str, str]) -> None:
    def git(*args: str) -> str:
        return subprocess.check_output(
            [
                "git",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=release@example.invalid",
                "-c",
                "commit.gpgSign=false",
                "-c",
                "tag.gpgSign=false",
                *args,
            ],
            cwd=tmp_path,
            env=gate,
            text=True,
        ).strip()

    git("init", "--quiet")
    git("commit", "--allow-empty", "-m", "fixture")
    sha = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/main", sha)
    git("tag", "-a", "v1.0.0", "-m", "annotated")
    git("tag", "v1.0.1")
    annotated = git("rev-parse", "refs/tags/v1.0.0")
    git("update-ref", "refs/tags/v1.0.2", annotated)

    def verify(name: str, event_sha: str = sha) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=tmp_path,
            env=gate
            | {
                "GITHUB_EVENT_NAME": "push",
                "GITHUB_SHA": event_sha,
                "GITHUB_REF": f"refs/tags/{name}",
                "GITHUB_REF_NAME": name,
            },
            capture_output=True,
            text=True,
            check=False,
        )

    for name, event_sha in [("v1.0.0", annotated), ("v1.0.1", sha)]:
        result = verify(name, event_sha)
        assert result.returncode == 0, result.stderr
    assert "Annotated tag name does not match" in verify("v1.0.2").stderr
    git("commit", "--allow-empty", "-m", "not in main")
    git("tag", "v1.0.3")
    assert "must point to the same commit" in verify("v1.0.3").stderr
    assert (
        "tagged commit must be in main history"
        in verify("v1.0.3", git("rev-parse", "HEAD")).stderr
    )
