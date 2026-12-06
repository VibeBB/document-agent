"""Minimal newline-delimited JSON-RPC MCP server using only the standard library."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from doc_records import (
    RECORDERS,
    records_digest,
    records_search,
    records_summary,
    workspace_path,
)

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
VERSION = json.loads(
    (PLUGIN_ROOT / ".plugin" / "plugin.json").read_text(encoding="utf-8")
)["version"]
RECORD_SCHEMAS = json.loads(
    (PLUGIN_ROOT / "scripts" / "records-schemas.json").read_text(encoding="utf-8")
)


def _object(properties: dict[str, Any], required: list[str]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


def _string(minimum: int = 1) -> dict[str, Any]:
    return {"type": "string", "minLength": minimum}


def _array(items: dict[str, Any]) -> dict[str, Any]:
    return {"type": "array", "items": items}


SLP_GATE_SCHEMA = _object(
    {
        "gate": _string(),
        "verdict": {"type": "string", "enum": ["pass", "fail", "unknown"]},
    },
    ["gate", "verdict"],
)
SLP_RESPOND_SCHEMA = _object(
    {
        "request": _string(),
        "status": {
            "type": "string",
            "enum": [
                "accepted",
                "in_progress",
                "done",
                "rejected",
                "deferred",
                "needs_info",
            ],
        },
        "reason": _string(0),
        "artifacts": _array(_string()),
        "gate_verdicts": _array(SLP_GATE_SCHEMA),
        "decision_refs": _array(_string()),
        "impression_refs": _array(_string()),
        "questions_for_user": _array(_string()),
    },
    [
        "request",
        "status",
        "artifacts",
        "gate_verdicts",
        "decision_refs",
        "impression_refs",
        "questions_for_user",
    ],
)


RECORD_SCHEMAS["vision_review"]["anyOf"] = [
    {"required": ["image_path"]},
    {"required": ["source_event_id"]},
]
TOOLS: list[dict[str, Any]] = [
    {
        "name": "doc_record_decision",
        "description": "Append a chained decision with options, principles, evidence.",
        "inputSchema": RECORD_SCHEMAS["decision"],
    },
    {
        "name": "doc_record_impression",
        "description": (
            "Append a stage impression: 400+ chars, facets, claims quoting exact "
            "tokens of cited artifacts, confidence, and upstream answers."
        ),
        "inputSchema": RECORD_SCHEMAS["impression"],
    },
    {
        "name": "doc_record_vision_review",
        "description": (
            "Append a primary, blind, or tiebreak image review with grounded "
            "claims and a lookback per claim. Advisory only."
        ),
        "inputSchema": RECORD_SCHEMAS["vision_review"],
    },
    {
        "name": "doc_record_reconcile",
        "description": "Reconcile primary, blind, and tiebreak reviews of one image.",
        "inputSchema": RECORD_SCHEMAS["reconcile"],
    },
    {
        "name": "doc_record_insight",
        "description": "Move an impression insight through its lifecycle.",
        "inputSchema": RECORD_SCHEMAS["insight"],
    },
    {
        "name": "doc_record_song_receipt",
        "description": "Receive a bard song addressed to doc (no reply loop).",
        "inputSchema": RECORD_SCHEMAS["song_receipt"],
    },
    {
        "name": "doc_record_read",
        "description": "Record that a sister artifact was taken in.",
        "inputSchema": RECORD_SCHEMAS["read"],
    },
    {
        "name": "doc_records_status",
        "description": "Summarize record counts, chain integrity, last Stop verdict.",
        "inputSchema": _object({}, []),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_records_digest",
        "description": "Family digest: open concerns, disputes, unread items, songs.",
        "inputSchema": _object({}, []),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_records_search",
        "description": "Search every plugin's impressions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "system": {"type": "string"},
                "kind": {"type": "string"},
                "stage": {"type": "string"},
                "artifact": {"type": "string"},
                "severity": {"type": "string"},
                "open_only": {"type": "boolean"},
                "limit": {"type": "integer", "minimum": 1},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_ux_inbox",
        "description": "List and validate liaison requests targeting doc.",
        "inputSchema": _object({}, []),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_ux_respond",
        "description": "Write a liaison response.",
        "inputSchema": SLP_RESPOND_SCHEMA,
    },
    {
        "name": "doc_lint",
        "description": "Run the deterministic doc linter.",
        "inputSchema": _object(
            {
                "brief": _string(),
                "mode": {"type": "string", "enum": ["full", "brief_only"]},
            },
            ["brief"],
        ),
    },
    {
        "name": "doc_figures",
        "description": "Inventory figures referenced by brief target documents.",
        "inputSchema": _object({"brief": _string()}, ["brief"]),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_figure",
        "description": "Describe figure metadata.",
        "inputSchema": _object({"path": _string()}, ["path"]),
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "doc_view_figure",
        "description": "Return a supported image inline for visual inspection.",
        "inputSchema": _object({"path": _string(), "session_id": _string()}, ["path"]),
        "annotations": {"readOnlyHint": True},
    },
]


for tool in TOOLS:
    schema = tool["inputSchema"]
    tool["inputSchema"] = {
        **schema,
        "properties": {
            **schema["properties"],
            "workspace": {
                "type": "string",
                "minLength": 1,
                "description": "Absolute path of the selected conversation workspace.",
            },
        },
        "required": [*schema.get("required", []), "workspace"],
    }


def _call(
    name: str, args: dict[str, Any], tool_call_id: object = None
) -> dict[str, Any]:
    args = args.copy()
    workspace = args.pop("workspace", None)
    if not isinstance(workspace, str) or not Path(workspace).is_absolute():
        raise ValueError(
            "workspace must be the absolute path of the conversation workspace"
        )
    root = workspace_path(workspace)
    if not root.is_dir():
        raise ValueError("workspace must be an existing directory")
    record_tools = {
        f"doc_record_{k.replace('-', '_')}": v for k, v in RECORDERS.items()
    }
    if name in record_tools:
        return record_tools[name](args, root)
    if name == "doc_records_status":
        return records_summary(root)
    if name == "doc_records_digest":
        return records_digest(root)
    if name == "doc_records_search":
        return records_search(args, root)
    if name == "doc_lint":
        from doc_figures import lint

        return lint(args["brief"], args.get("mode", "full"), root)
    if name in {"doc_figures", "doc_figure", "doc_view_figure"}:
        from doc_figures import figure_metadata, figures, view_figure

        if name == "doc_figures":
            return figures(args["brief"], root)
        if name == "doc_figure":
            return figure_metadata(args["path"], root)
        result = view_figure(
            args["path"],
            root,
            tool_call_id=tool_call_id,
            session_id=args.get("session_id"),
        )
        image = result.pop("image", None)
        text = result.pop("text", None)
        content: list[dict[str, Any]] = []
        if image:
            content.append(
                {"type": "image", "mimeType": image["mime_type"], "data": image["data"]}
            )
        if isinstance(text, str):
            content.append({"type": "text", "text": text})
        if content:
            result["content"] = content
        return result
    if name in {"doc_ux_inbox", "doc_ux_respond"}:
        import doc_slp

        return (
            doc_slp.ux_inbox(root)
            if name == "doc_ux_inbox"
            else doc_slp.ux_respond(args, root)
        )
    raise ValueError(f"unknown tool: {name}")


def _result(value: dict[str, Any], *, error: bool = False) -> dict[str, Any]:
    content = value.get("content")
    if not isinstance(content, list):
        content = [{"type": "text", "text": json.dumps(value, ensure_ascii=False)}]
    structured = {key: item for key, item in value.items() if key != "content"}
    return {"content": content, "structuredContent": structured, "isError": error}


def _handle(message: object) -> dict[str, Any] | None:
    if not isinstance(message, dict):
        return {
            "jsonrpc": "2.0",
            "id": None,
            "error": {"code": -32600, "message": "invalid request"},
        }
    request = message
    method = request.get("method")
    request_id = request.get("id")
    if not isinstance(method, str):
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32600, "message": "method is required"},
        }
    if method.startswith("notifications/"):
        return None
    if method == "initialize":
        params = request.get("params")
        protocol = (
            params.get("protocolVersion", "2024-11-05")
            if isinstance(params, dict)
            else "2024-11-05"
        )
        value: object = {
            "protocolVersion": protocol,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "doc", "version": VERSION},
        }
    elif method == "ping":
        value = {}
    elif method == "tools/list":
        value = {"tools": TOOLS}
    elif method == "tools/call":
        params = request.get("params")
        try:
            if not isinstance(params, dict) or not isinstance(params.get("name"), str):
                raise ValueError("params.name is required")
            arguments = params.get("arguments", {})
            if not isinstance(arguments, dict):
                raise ValueError("params.arguments must be an object")
            result = _call(params["name"], arguments, tool_call_id=request_id)
            wrapped = _result(result, error=result.get("ok") is False)
        except (KeyError, OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            wrapped = _result({"ok": False, "errors": [str(exc)]}, error=True)
        value = wrapped
    elif method in {"resources/list", "resources/templates/list", "prompts/list"}:
        value = (
            {"resources": []}
            if method == "resources/list"
            else {"templates": []}
            if method == "resources/templates/list"
            else {"prompts": []}
        )
    else:
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32601, "message": f"unknown method: {method}"},
        }
    if request_id is None:
        return None
    return {"jsonrpc": "2.0", "id": request_id, "result": value}


def serve() -> int:
    for line in sys.stdin:
        try:
            message = json.loads(line)
            response = _handle(message)
            if response is not None:
                sys.stdout.write(
                    json.dumps(response, ensure_ascii=False, separators=(",", ":"))
                    + "\n"
                )
                sys.stdout.flush()
        except (json.JSONDecodeError, OSError) as exc:
            print(f"doc MCP server: {exc}", file=sys.stderr)
    return 0
