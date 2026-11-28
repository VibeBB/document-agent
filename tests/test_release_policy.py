"""Exercise the signed release gate without calling GitHub."""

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
        '*) printf "%s\\n" "$POLICY" ;;\nesac\n'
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


def test_tag_signature_and_main_ancestry(tmp_path: Path, gate: dict[str, str]) -> None:
    gnupg = tmp_path / "signing"
    gnupg.mkdir(mode=0o700)
    identity = "Test release <release@example.invalid>"
    signing_env = gate | {"GNUPGHOME": str(gnupg)}

    def run(*args: str) -> str:
        return subprocess.check_output(
            args, cwd=tmp_path, env=signing_env, text=True
        ).strip()

    run(
        "gpg",
        "--batch",
        "--passphrase",
        "",
        "--quick-generate-key",
        identity,
        "ed25519",
        "sign",
        "1d",
    )
    run("git", "init", "--quiet")
    run(
        "git",
        "-c",
        f"user.name={identity}",
        "-c",
        "user.email=release@example.invalid",
        "commit",
        "--allow-empty",
        "-m",
        "fixture",
    )
    sha = run("git", "rev-parse", "HEAD")
    run("git", "update-ref", "refs/remotes/origin/main", sha)
    run(
        "git",
        "-c",
        "user.name=Test",
        "-c",
        "user.email=release@example.invalid",
        "tag",
        "-s",
        "-u",
        identity,
        "v1.0.0",
        "-m",
        "signed",
    )
    run("git", "tag", "v1.0.1")
    run(
        "git",
        "update-ref",
        "refs/tags/v1.0.2",
        run("git", "rev-parse", "refs/tags/v1.0.0"),
    )
    verify_env = gate | {
        "GITHUB_EVENT_NAME": "push",
        "GITHUB_SHA": sha,
        "RELEASE_TAG_PUBLIC_KEY": run("gpg", "--armor", "--export", identity),
    }

    def verify(name: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["bash", str(SCRIPT)],
            cwd=tmp_path,
            env=verify_env
            | {"GITHUB_REF": f"refs/tags/{name}", "GITHUB_REF_NAME": name},
            capture_output=True,
            text=True,
            check=False,
        )

    signed = verify("v1.0.0")
    assert signed.returncode == 0, signed.stderr
    assert "Expected an annotated tag" in verify("v1.0.1").stderr
    assert "Signed tag name does not match" in verify("v1.0.2").stderr
    run("git", "update-ref", "-d", "refs/remotes/origin/main")
    assert "tagged commit must be in main history" in verify("v1.0.0").stderr
