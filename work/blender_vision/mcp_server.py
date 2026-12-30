"""Zero-dependency Model Context Protocol (MCP) stdio server for `blender_vision`.

Exposes `render_blender_model`, `inspect_3d_scene`, and `compare_3d_renders` over JSON-RPC 2.0
stdio, returning real multimodal MCP `image` (PNG base64) + `text` content blocks.

Run via:
    blender-vision mcp
    # or
    python3 -m blender_vision mcp
"""

from __future__ import annotations

import json
import sys
from typing import Any

from . import __version__
from .agent_tool import execute_tool_call, get_tool_schemas


def _send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def _handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    # Notifications have no id and expect no response
    if req_id is None and method.startswith("notifications/"):
        return None

    if method == "initialize":
        proto = params.get("protocolVersion") or "2024-11-05"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": proto,
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "blender-vision",
                    "version": __version__,
                },
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"tools": get_tool_schemas("mcp")},
        }

    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        res = execute_tool_call(name, arguments, include_base64=True)

        content: list[dict[str, Any]] = []
        if res.get("image_base64"):
            content.append({
                "type": "image",
                "data": res["image_base64"],
                "mimeType": res.get("image_mime_type", "image/png"),
            })
        text_body = res.get("summary_text") or json.dumps(
            {k: v for k, v in res.items() if k != "image_base64"}, indent=2
        )
        if not res.get("success") and res.get("error"):
            text_body = f"ERROR: {res['error']}\n\n{text_body}"
        content.append({"type": "text", "text": text_body})

        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": content,
                "isError": not bool(res.get("success")),
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio() -> None:
    """Run JSON-RPC 2.0 MCP server reading newline-delimited messages from stdin."""
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            _send({
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            })
            continue

        resp = _handle_request(req)
        if resp is not None:
            _send(resp)
