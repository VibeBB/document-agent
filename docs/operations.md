# Operations

## AgentCanvas MCP workspace binding

Every MCP tool call requires the absolute path of a workspace registered in
`$HOME/.openhands/workspaces.json` by default. Custom deployments can set
`OH_PERSISTENCE_DIR` in the broker process through operator-controlled
configuration; the bundled MCP configuration does not expand it from
conversation secrets. The registry includes registered projects within the
state's `agent-canvas/workspaces` directory.
The launcher rejects missing, unregistered,
parent and symlink paths. Doc validates the path before running host tools.
This binding is not authenticated per conversation: the model can name any
registered workspace. Do not register workspaces that this agent must not access.

## 2026-12-06 tooling update

- [uv 0.13.11](https://github.com/astral-sh/uv/releases/tag/0.13.11),
  [0.13.12](https://github.com/astral-sh/uv/releases/tag/0.13.12), and
  [0.13.13](https://github.com/astral-sh/uv/releases/tag/0.13.13): adopt
  credential selection/redaction, archive extraction, and resolver fixes
  through the existing required version. Keep preview indexes and lockfile
  features disabled; no package-index migration or Pyodide build is needed.
  The managed Python refresh does not change the selected Python minor.
- [Harden-Runner v2.24.0](https://github.com/step-security/harden-runner/releases/tag/v2.24.0):
  adopt the network attribution, DNS, and cache-mode fixes without changing
  network policy or enabling the enterprise Secure Registry.
- [setup-uv v10.4.1](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.1)
  and [v10.4.2](https://github.com/astral-sh/setup-uv/releases/tag/v10.4.2):
  adopt the checksum refresh and version-manifest mirror fix. Keep the current
  mirror policy and resolve the version from the project pin where configured.

- [OpenHands SDK and tools 1.67.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.67.0):
  adopt the pause and condensation fixes for SDK conversations, URL-safe
  Fernet derivation, and fail-closed settings reads in server builds. Existing
  encrypted tokens retain the same key bytes. Keep the configured models and
  gateway metadata behavior; this update does not deploy the remote server.

Operational detail for maintainers and installers: the release process,
plugin update caveats, runtime surfaces, and verification recipes. For a
product overview see the [README](../README.md).

## Supported runtime and availability

The plugin manifest and Python project declare the release version. The
supported OpenHands Software Agent SDK is v1.73.1, with Python 3.12+
for repository development. There is no doc tools image: hooks and the MCP
server invoke host `python3`; plugin record, liaison, figure, and lint
scripts use only the Python standard library. The SDK/tool packages are
installed by the repository’s `sdk-check` development group for plugin-load
verification, not as a runtime dependency embedded in the plugin. Initial
installation steps are in the [product README](../README.md).

## Release process

1. Run `git ls-remote --exit-code --tags origin refs/tags/vX.Y.Z` with the
   intended version. Continue only if it finds no tag (exit status 2).
   If the tag exists, choose another version; if the lookup fails, resolve
   the error before proceeding.
2. On a branch from `main`, run `uv run python scripts/bump_version.py X.Y.Z`
   locally with the new version. This keeps the plugin manifest, package,
   skill frontmatter, and lockfile in sync.
3. Open a PR for the version changes and merge it after the required reviews
   and checks. Confirm CI passed on the resulting `main` commit.
4. Create a `vX.Y.Z` tag on that commit and push that exact tag. Both
   lightweight and annotated tags are accepted; no signature is required.
5. **Release** verifies the tag, version, main ancestry, and the
   `production` environment policy. It runs CI, smoke-tests the plugin
   install at the tagged commit, and builds its ZIP. After a reviewer
   approves the deployment, it publishes the ZIP against the existing tag.

Set `production` to require reviewers and allow only tag pattern `v*`;
disable administrator bypass. The workflow never creates or changes tags.
If a check fails, diagnose it before retrying; do not move the tag.

## Updating the plugin

Agent Canvas caches a plugin repository per source string. If a new ref does
not take effect, uninstall the plugin, delete
`~/.openhands/cache/extensions/document-agent-*` and its `.lock` file, and
install again; then confirm the installed plugin's `resolved_ref` matches the
intended commit:

```bash
curl -sS -H "X-Session-API-Key: $KEY" http://127.0.0.1:8000/api/plugins/installed
```

## If sub-agents do not activate

`/doc:write` and `/doc:launch` use `task` only when it is in the
conversation's tool list. Otherwise they run their stages in the parent
conversation and report the no-task fallback. Since
SDK 1.51.0, the profile's `tools` is the only tool control: add
`task_tool_set` there. The retired `enable_sub_agents` and
`enable_switch_llm_tool` switches still fold into `tools` with a deprecation
warning until they are removed in SDK 1.56.0.

Sister inquiries through `task` need the sister plugin installed in the
same Agent Canvas. `/doc:doctor` lists which sisters it can see; missing
sisters are recorded as `not_available` and their facts come from their
workspace artifacts only.

## OpenHands runtime surfaces

- `model:` resolves through `LLMProfileStore` (`~/.openhands/profiles/`):
  `vibebb-author` for `doc-writer`, `doc-liaison`, and `doc-launch`;
  `vibebb-review` for `doc-review`. The `session_start` hook
  `ensure_llm_profiles.py` copies the conversation's `active_profile` into
  those names only when they are absent, and reports whether the review
  profile appears vision-capable.
- `permission_mode: never_confirm` is set on all four agents. Their prompt
  contracts limit product-document writes to the assigned stage; hooks
  protect generated lint and record artifacts separately.
- Sub-agents do not inherit plugin hooks, so each agent declares
  `protect-lint-report` and `safety-rail` in its frontmatter with the same
  commands as `hooks/hooks.json` (a test keeps them identical).
- `safety-rail` denies a deterministic denylist of terminal commands
  (root/home `rm -rf`, block-device writes, power commands, and the git
  operations the work contract bans). It is a narrow pattern matcher, not a
  security analyzer.
- The plugin root resolves in this order: `$DOC_PLUGIN_ROOT`,
  `$OPENHANDS_PROJECT_DIR/plugins/doc`, `$HOME/.agents/plugins/doc`,
  `$HOME/.openhands/plugins/installed/doc`.

## Verification

```bash
uv sync --locked --group sdk-check
uv run ruff check . && uv run ruff format --check .
uv run pyright
uv run pytest -q
uv run python scripts/verify_docs.py
uv run python scripts/check_shared_hooks.py
uv run python scripts/check_shared_workflows.py
uv run --group sdk-check python scripts/check_plugin_load.py
```

The CI job also lints both shipped examples in full mode:

```bash
uv run python plugins/doc/skills/doc-lint/scripts/doc_lint.py \
  --root plugins/doc/skills/doc-lint/examples/desk-timer \
  --brief plugins/doc/skills/doc-lint/examples/desk-timer/doc-work/desk-timer/doc-brief.json \
  --no-write
uv run python plugins/doc/skills/doc-lint/scripts/doc_lint.py \
  --root plugins/doc/skills/doc-lint/examples/desk-timer-launch \
  --brief plugins/doc/skills/doc-lint/examples/desk-timer-launch/doc-work/desk-timer/doc-brief.json \
  --no-write
```

Coverage must meet the floors in `[tool.vibebb-coverage]` and `fail_under`
in `pyproject.toml` ([test-coverage.md](test-coverage.md)).

pytest selects subsets directly for a faster local check — `-k <expr>`, a
test path, or `-n 0` to disable the default `-n auto` workers:

```bash
uv run pytest -q tests/test_doc_lint.py
uv run pytest -q -k hooks
uv run pytest -q -n 0
```

Lint a workspace by hand (from its root):

```bash
python3 plugins/doc/skills/doc-lint/scripts/doc_lint.py --brief doc-work/<slug>/doc-brief.json --no-write
```

## Dependency updates

`.github/workflows/check-dependency-updates.yml` runs
`scripts/check_dependency_updates.py` weekly and aggregates update candidates
(PyPI direct/lock drift, the uv pin, Python minor, GitHub Actions pins
including subpath actions like `github/codeql-action/upload-sarif`, uvx tool
pins, and direct-download pins such as the zizmor wheel, the actionlint
release tarball, and trivy `version:` inputs) into a "Dependency update check
report" issue. Deferrals with reasons and re-check deadlines live in
`scripts/dependency_update_deferrals.json`.
Fetch failures are reported as unknown and keep the issue open until they
resolve.

The workflow also runs on pull requests that touch the collector's files
(the script, its tests, the deferrals file, or the workflow itself) and on
`workflow_dispatch` with `report_only: true`; in both cases it writes the
report to the step summary and a `dependency-update-report` artifact and
skips the tracking-issue update.


### 2026-11-14 dependency sweep

sdk/tools `==1.59.0` -> `==1.62.0`, ruff `0.17.3` -> `0.17.5`, uv `==0.13.6` -> `==0.13.8` (uv-pin deferral entry consumed), harden-runner v2.22.3 -> v2.22.4, docker/login-action v4.7.0 -> v4.8.0, codeql-action v4.39.1 -> v4.39.3, zizmor `1.31.1` -> `1.32.0`, trivy `v0.76.1` -> `v0.76.2`; `pydantic` floated to 2.14.3 in the lock and `mcp` floats to 2.x transitively (test-client API unchanged). Full changelog review: [SDK v1.62.0 feature evaluation](research/sdk-v1.62.0-feature-evaluation.md). Adopted: `${PLUGIN_ROOT}` first candidate in hooks.json/.mcp.json command resolution (SDK 1.61.0 #6542). Deferrals unchanged (Python 3.15 default); the uv-pin deferral entry was removed as applied.

### 2026-10-29 dependency sweep

sdk/tools `==1.55.1` -> `==1.59.0`, pytest `9.1.1` -> `9.2.0`, ruff `0.17.1` -> `0.17.3` (lock), uv `==0.13.1` -> `==0.13.6`, codeql-action v4.39.0 -> v4.39.1, harden-runner v2.22.1 -> v2.22.3, setup-uv v10.3.0 -> v10.3.3, trivy `v0.76.0` -> `v0.76.1`. Full changelog review: [SDK v1.59.0 feature evaluation](research/sdk-v1.59.0-feature-evaluation.md). Deferrals unchanged (mcp 2.x, Python 3.15 default); mcp reason refreshed to cite SDK 1.59.0.

### 2026-10-18 dependency sweep

sdk/tools `==1.54.0` -> `==1.55.1`, ruff `==0.17.0` -> `==0.17.1`, uv `==0.13.0` -> `==0.13.1`, zizmor `1.30.1` -> `1.31.1`, trivy `v0.75.0` -> `v0.76.0`, codeql-action v4.38.3 -> v4.39.0. Full changelog review: [SDK v1.55.1 feature evaluation](research/sdk-v1.55.1-feature-evaluation.md). Deferrals unchanged (mcp 2.x, Python 3.15 default); reasons refreshed to cite SDK 1.55.1.

## Repository settings the CI design assumes

- **Dependency graph** must stay enabled (Settings → Advanced security);
  `dependency-review.yml` fails with "not supported on this repository"
  without it. The check is intentionally not required — it only reports on
  `pull_request` events.
- **Required checks** are `verify (3.12)`, `verify (3.13)`, `plugin-load`,
  and `zizmor`. Python 3.14 is not a required check. No `pull_request` trigger
  may gain a paths filter, or a required check can be skipped and auto-merge
  stalls.

## CI runner network auditing

CI and image-publishing jobs use `step-security/harden-runner` in audit-only mode. It observes network egress without blocking requests; per-run insights are available in the GitHub Actions job summary.

## Python canary promotion policy

The `3.15` canary leg in `ci.yml` is advisory: step-level
`continue-on-error` converts its failure into a `::warning::` signal so a
forward-incompatible interpreter never blocks the gate chain. Promote it
to a required matrix leg only when all of these hold:

1. The interpreter is a stable release — release candidates and earlier
   pre-releases stay advisory.
2. Every required dependency publishes wheels carrying the new ABI tag.
   The blockers seen so far are `cadquery-ocp-novtk` (no `cp315` wheels)
   and PyO3-based transitive pins such as `fastuuid` via the OpenHands
   SDK. The leg detects the landing itself: it goes green once wheels
   exist.
3. Three consecutive green runs on main — weekly or push-triggered runs
   with no canary `::warning::` in their logs.

Promotion moves `3.15` into the required version list and drops the
`continue-on-error`/`::warning::` reporting step; record the adoption in
`docs/dependency-updates.md` where that file exists, otherwise in this
section. A regression after promotion is handled like any main CI
failure — the leg does not silently revert to advisory.

## Settings-level posture (recorded decisions)

The following live in repository Settings rather than code:

- Keep the required checks on `main` and require code-owner review for
  owned paths. The version-bump PR follows those rules and is merged by a
  maintainer, not the release workflow.
- The Dependency graph must stay enabled for `dependency-review.yml` to
  evaluate pull requests.
- Configure the `production` environment as
  described in the [release process](#release-process). **Release** verifies,
  smoke-tests, and builds after a version tag push.


- 2026-11-21: Dependency sweep. sdk/tools `==1.62.0` -> `==1.63.1`, uv `==0.13.8`
  -> `==0.13.9`, harden-runner v2.23.0, setup-uv v10.4.0, codeql-action
  v4.39.4, dependency-review-action v5.0.1, scorecard-action v2.6.0.
  Full changelog review:
  [SDK v1.63.1 feature evaluation](research/sdk-v1.63.1-feature-evaluation.md).

## Dependency update sweep procedure

When sweeping dependencies to latest releases:

1. Refresh `EXPECTED` hashes from the repo's actual canonical files
   (`sha256sum`); never copy a value from another repo.
2. Regenerate every lockfile (`uv.lock` plus language-specific locks).
3. Grep the whole repo for the previous version literals to catch a
   second hardcoded copy outside the checker's covered files.
4. Verify heavyweight pins end-to-end (download the artifact and run it);
   "latest" is not always adoptable.
5. This repo ships no image, so the Trivy publish-gate lessons do not
   apply; done means post-merge CI runs are green.

- 2026-10-29: Added `scripts/lint_workflows_local.sh`
  for local workflow lint parity with workflow-lint.yml.

- 2026-11-29: Dependency sweep. sdk/tools `==1.63.1` -> `==1.64.1`, uv `==0.13.9`
  -> `==0.13.10`, zizmor `1.32.0` -> `1.33.1`, codeql-action v4.39.5,
  anchore/sbom-action v0.24.4 where used. Repo-specific updates: ruff 0.17.5 -> 0.17.6.
  Full changelog review:
  [SDK v1.64.1 feature evaluation](research/sdk-v1.64.1-feature-evaluation.md).

- 2026-11-30: Dependency sweep. sdk/tools `==1.64.1` -> `==1.65.0`;
  Python lockfiles regenerated with current compatible transitive versions.
  Full changelog review:
  [SDK v1.65.0 feature evaluation](research/sdk-v1.65.0-feature-evaluation.md).

- 2026-12-10: Dependency sweep. sdk/tools `==1.66.0` -> `==1.67.0`,
  codeql-action v4.39.5 -> v4.39.6; Python lockfiles regenerated without a
  broad transitive upgrade.
  Full changelog review:
  [SDK v1.67.0 feature evaluation](research/sdk-v1.67.0-feature-evaluation.md).

- 2026-12-26: Dependency sweep. mcp `2.3.0` -> `2.4.1`, harden-runner `v2.24.0` -> `v2.24.1`, and Python lockfiles were regenerated with uv 0.14.0, including checker-visible transitive maintenance updates. Heavyweight external artifacts were downloaded and hash-verified before pinning. The dependency checker reports zero non-deferred outdated rows after the sweep. Full changelog review: [dependency sweep 2026-12-26](research/dependency-sweep-2026-12-26.md).
  Repo-specific updates: no repository-specific toolchain update.

- 2026-12-18: Dependency sweep. sdk/tools `==1.67.0` -> `==1.73.1`,
  uv `==0.13.13` -> `==0.14.0`, pytest-xdist `3.8.0` -> `3.9.0`,
  ruff `0.17.6` -> `0.17.8`, and codeql-action v4.39.6 -> v4.39.7.
  Python lockfiles were regenerated with uv 0.14.0, including checker-visible
  transitive maintenance updates.
  The dependency checkers now parse uv dry-run update lines from stderr as well
  as stdout because uv 0.14.0 emits those lines on stderr; this keeps the
  transitive-drift surface exhaustive.
  Full shared changelog review:
  [SDK v1.73.1 feature evaluation](research/sdk-v1.73.1-feature-evaluation.md).
  No repo-specific external tool pin changed in this sweep.
