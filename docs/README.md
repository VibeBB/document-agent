# document-agent documentation

This index points to the reader-facing overview, implementation references,
contracts, operations guides, research notes, and accepted architecture
decisions.

## Start here

| Document | Contents |
| --- | --- |
| [Product README](../README.md) | What doc does, what to provide, how the VibeBB plugins cooperate, and how to start |
| [Architecture](architecture.md) | Components, trust boundaries, workspace data flow, and runtime |
| [Workflow](workflow.md) | Write, launch, interview, review, and evidence-recording stages |
| [Sister cooperation](sister-cooperation.md) | Fact ownership, SLP v2, hash checks, and current compatibility |

## Plugin reference

| Document | Contents |
| --- | --- |
| [Agents](agents.md) | Agent roles, models, tools, budgets, and write boundaries |
| [Skills](skills.md) | All model-invocable skills and the path-triggered rule |
| [Commands](commands.md) | Slash commands, CLI entry points, and exit behavior |
| [MCP tools](mcp.md) | Stdio server and every registered tool’s inputs, outputs, errors, and effects |
| [Hooks](hooks.md) | Every event, matcher, hook action, and failure behavior |

## Contracts and operations

| Document | Contents |
| --- | --- |
| [Contracts](contracts.md) | Brief/report, VRP, SLP, figure observation, and policy JSON contracts |
| [Document brief contract](doc-brief-contract.md) | Canonical brief, facts, sources, targets, and lint-report structure |
| [Records and vision](records-and-vision.md) | VRP v1 records, figure inspection, hash binding, and Stop checks |
| [Performance and limits](performance-and-limits.md) | Measured example lint times, file counts, size limits, and known constraints |
| [Operations](operations.md) | Install, runtime, troubleshooting, release, and verification |
| [Development](development.md) | Repository map, safe extension points, and contributor checks |
| [Test coverage](test-coverage.md) | C0/C1/C2/MCC/MC/DC and boundary coverage, floors, test-design techniques |
| [Improvement notes](improvement-notes.md) | Refactor findings and their implementation status |

## Repository policies

| Document | Contents |
| --- | --- |
| [Working contract](../AGENTS.md) | Implementation and repository invariants |
| [Contributing](../CONTRIBUTING.md) | Contributor setup and review guidance |
| [Security](../SECURITY.md) | Vulnerability reporting and scope |
| [Third-party notices](../THIRD_PARTY_NOTICES.md) | Third-party licenses |

## Research

| Document | Contents |
| --- | --- |
| [SDK v1.50.0 evaluation](research/sdk-v1.50.0-feature-evaluation.md) | SDK v1.50.0 and uv 0.12.21 adoption review |
| [SDK v1.50.1 evaluation](research/sdk-v1.50.1-feature-evaluation.md) | SDK v1.50.1 adoption decisions |
| [SDK v1.51.0 evaluation](research/sdk-v1.51.0-feature-evaluation.md) | SDK v1.51.0 and uv 0.12.22 adoption review |
| [SDK v1.52.0 evaluation](research/sdk-v1.52.0-feature-evaluation.md) | SDK v1.52.0 adoption review |
| [SDK v1.54.0 evaluation](research/sdk-v1.54.0-feature-evaluation.md) | SDK v1.54.0 adoption review |
| [SDK v1.55.1 evaluation](research/sdk-v1.55.1-feature-evaluation.md) | SDK v1.55.1 adoption review |
| [SDK v1.59.0 evaluation](research/sdk-v1.59.0-feature-evaluation.md) | SDK v1.59.0 adoption review |
| [SDK v1.62.0 evaluation](research/sdk-v1.62.0-feature-evaluation.md) | SDK v1.62.0 adoption review |
| [SDK v1.63.1 evaluation](research/sdk-v1.63.1-feature-evaluation.md) | SDK v1.63.1 adoption review |
| [`research/sdk-v1.64.1-feature-evaluation.md`](research/sdk-v1.64.1-feature-evaluation.md) | OpenHands SDK v1.64.1 adoption review |
| [`research/sdk-v1.65.0-feature-evaluation.md`](research/sdk-v1.65.0-feature-evaluation.md) | OpenHands SDK v1.65.0 adoption review |
| [`research/sdk-v1.67.0-feature-evaluation.md`](research/sdk-v1.67.0-feature-evaluation.md) | OpenHands SDK v1.67.0 adoption review |
| [`research/sdk-v1.73.1-feature-evaluation.md`](research/sdk-v1.73.1-feature-evaluation.md) | OpenHands SDK v1.73.1 adoption review |
| [Agent Canvas v1.25 evaluation](research/ac-v1.25-feature-evaluation.md) | Agent Canvas / OpenHands platform surface adoption review |

## Accepted architecture decisions

| ADR | Decision |
| --- | --- |
| [0001](adr/ADR-0001-task-subagent-plugin.md) | Use `task` sub-agents with a parent-written context file |
| [0002](adr/ADR-0002-fact-grounded-doc-brief.md) | Require every product claim to cite a brief fact |
| [0003](adr/ADR-0003-sister-inquiry-and-user-interview.md) | Gather sister-owned facts and interview the user for intent |
| [0004](adr/ADR-0004-lint-report-protection.md) | Allow only `doc_lint.py` to write the lint report |
| [0005](adr/ADR-0005-quality-document-extension.md) | Reserve quality-document kinds for a later schema |
| [0006](adr/ADR-0006-fact-grounded-launch-material.md) | Bind launch claims and messaging to schema 0.2 facts |
| [0007](adr/ADR-0007-vision-lane.md) | Inspect and record figures and user-attached images |
| [0008](adr/ADR-0008-records-liaison-mcp.md) | Combine standard-library MCP tools, VRP, SLP v2, and hash-bound facts |
| [0009](adr/ADR-0009-structural-coverage.md) | Structural coverage gate (C0, C1, C2, MC/DC, boundaries) |
| [0010](adr/ADR-0010-vrp-v2-records.md) | VRP v2 records, blind figure review and song receipts |
