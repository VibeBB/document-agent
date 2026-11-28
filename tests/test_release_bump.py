"""Test the bump PR workflow's version and write boundaries without GitHub."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "release_bump.sh"
REPOSITORY = "VibeBB/document-agent"
PR_URL = f"https://github.com/{REPOSITORY}/pull/123"
BUMP_BRANCH = "bot/release-bump-v0.1.1-4242"

VERSION_FILES = [
    "plugins/doc/.plugin/plugin.json",
    "pyproject.toml",
    "plugins/doc/skills/doc-lint/SKILL.md",
    "plugins/doc/skills/doc-craft/SKILL.md",
    "uv.lock",
]


def _make_repo(tmp_path: Path, version: str = "0.1.0") -> Path:
    root = tmp_path / "repo"
    (root / "plugins/doc/.plugin").mkdir(parents=True)
    (root / "plugins/doc/skills/doc-lint").mkdir(parents=True)
    (root / "plugins/doc/skills/doc-craft").mkdir(parents=True)
    (root / "plugins/doc/.plugin/plugin.json").write_text(
        f'{{\n  "name": "doc",\n  "version": "{version}"\n}}\n',
        encoding="utf-8",
    )
    (root / "pyproject.toml").write_text(
        f'[project]\nname = "document-agent"\nversion = "{version}"\n\n'
        '[tool.ruff]\ntarget-version = "py312"\n',
        encoding="utf-8",
    )
    for skill in ("doc-lint", "doc-craft"):
        (root / f"plugins/doc/skills/{skill}/SKILL.md").write_text(
            f"---\nname: {skill}\nversion: {version}\nlicense: BSD-3-Clause\n---\n",
            encoding="utf-8",
        )
    (root / "uv.lock").write_text(
        '[[package]]\nname = "other"\nversion = "9.9.9"\n\n'
        f'[[package]]\nname = "document-agent"\nversion = "{version}"\n'
        'source = { virtual = "." }\n',
        encoding="utf-8",
    )
    return root


GIT_STUB = """#!/usr/bin/env bash
set -eu
printf 'git %s\\n' "$*" >> "$CALLS"
case "$1:$*" in
  ls-remote:*--tags*) exit "${TAG_STATUS:-2}" ;;
  ls-remote:*--heads*) exit "${BRANCH_STATUS:-2}" ;;
  rev-parse:*|write-tree:*) echo "$TREE" ;;
  fetch:*|add:*|-c:*|push:*) ;;
  *) exit 99 ;;
esac
"""

GH_STUB = """#!/usr/bin/env bash
set -eu
printf 'gh %s\\n' "$*" >> "$CALLS"
case "$1:$2" in
  pr:list) printf '%s\\n' "${EXISTING_PR:-}" ;;
  pr:create) printf '%s\\n' "$PR_URL" ;;
  *) exit 99 ;;
esac
"""


@pytest.fixture
def bump(tmp_path: Path) -> tuple[Path, dict[str, str], Path]:
    repo = _make_repo(tmp_path)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in (("git", GIT_STUB), ("gh", GH_STUB)):
        stub = bin_dir / name
        stub.write_text(body, encoding="utf-8")
        stub.chmod(0o755)
    calls = tmp_path / "calls"
    env = {
        k: v
        for k, v in os.environ.items()
        if k != "BASH_ENV" and not k.startswith("BASH_FUNC_")
    }
    env.update(
        PATH=f"{bin_dir}:{env['PATH']}",
        RELEASE_BUMP_REPO_ROOT=str(repo),
        BUMP="patch",
        SET_VERSION="",
        DRY_RUN="false",
        GITHUB_STEP_SUMMARY=str(tmp_path / "summary"),
        GITHUB_REPOSITORY=REPOSITORY,
        GITHUB_RUN_ID="4242",
        CALLS=str(calls),
        TREE="fixture-tree",
        PR_URL=PR_URL,
    )
    return repo, env, calls


def _run(env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False
    )


def test_open_bump_pr_only(bump: tuple[Path, dict[str, str], Path]) -> None:
    repo, env, calls = bump
    result = _run(env)
    assert result.returncode == 0, result.stderr
    log = calls.read_text(encoding="utf-8")
    assert [line for line in log.splitlines() if line.startswith("git push ")] == [
        f"git push origin HEAD:refs/heads/{BUMP_BRANCH}"
    ]
    assert f"gh pr create --repo {REPOSITORY} --base main --head {BUMP_BRANCH}" in log
    assert "gh pr merge" not in log
    assert "gh release" not in log
    assert all(str(path) in log for path in VERSION_FILES)
    assert all(
        "0.1.1" in (repo / path).read_text(encoding="utf-8") for path in VERSION_FILES
    )


def test_existing_pr_is_reused(bump: tuple[Path, dict[str, str], Path]) -> None:
    repo, env, calls = bump
    result = _run(env | {"EXISTING_PR": PR_URL})
    assert result.returncode == 0, result.stderr
    log = calls.read_text(encoding="utf-8")
    assert "gh pr list" in log
    assert "git push" not in log
    assert "gh pr create" not in log
    assert 'version = "0.1.0"' in (repo / "pyproject.toml").read_text(encoding="utf-8")


def test_resume_pushed_branch(bump: tuple[Path, dict[str, str], Path]) -> None:
    _, env, calls = bump
    result = _run(env | {"BRANCH_STATUS": "0"})
    assert result.returncode == 0, result.stderr
    log = calls.read_text(encoding="utf-8")
    assert f"git fetch --no-tags origin refs/heads/{BUMP_BRANCH}" in log
    assert "git push" not in log
    assert "gh pr create" in log


def test_dry_run_does_not_write(bump: tuple[Path, dict[str, str], Path]) -> None:
    repo, env, calls = bump
    before = [(repo / path).read_bytes() for path in VERSION_FILES]
    result = _run(env | {"DRY_RUN": "true", "SET_VERSION": "v1.0.0"})
    assert result.returncode == 0, result.stderr
    assert calls.read_text(encoding="utf-8").splitlines() == [
        "git ls-remote --exit-code --tags origin refs/tags/v1.0.0"
    ]
    assert [(repo / path).read_bytes() for path in VERSION_FILES] == before


@pytest.mark.parametrize(
    ("settings", "error"),
    [
        ({"TAG_STATUS": "0"}, "already exists"),
        ({"TAG_STATUS": "128"}, "could not check"),
        ({"SET_VERSION": "broken"}, "is not X.Y.Z"),
        ({"SET_VERSION": "0.1.0"}, "must be greater"),
    ],
)
def test_refuses_invalid_or_unverified_version(
    bump: tuple[Path, dict[str, str], Path], settings: dict[str, str], error: str
) -> None:
    _, env, calls = bump
    result = _run(env | settings)
    assert result.returncode != 0
    assert error in result.stderr
    if calls.exists():
        log = calls.read_text(encoding="utf-8")
        assert "git push" not in log
        assert "gh pr create" not in log
