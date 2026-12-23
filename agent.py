#!/usr/bin/env python3
"""Memoria demo agent: an agent that remembers across restarts.

A tiny, dependency-free Python agent that talks to Memoria's remote MCP
server over HTTPS (JSON-RPC 2.0, Streamable HTTP transport). It can:

  save a memory    -> signed, verified receipt from Memoria
  recall a memory  -> in a brand-new process, with no local state
  fetch a receipt  -> cryptographic proof the memory was recorded

The point of the demo: kill the process, start a fresh one, and the agent
still knows what it learned -- because the memory lives in Memoria, not
in the chat, a file, or this program's memory.

Usage:
  export MEMORIA_API_KEY="mem_your_key_here"
  python3 agent.py save "Our staging deploy freezes Fridays 16:00 UTC"
  python3 agent.py recall "when does staging deploy freeze?"
  python3 agent.py receipt mem-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx

No third-party packages required (Python 3.9+ standard library only).
MIT licensed.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

ENDPOINT = os.environ.get("MEMORIA_MCP_URL", "https://www.memoriaagent.site/mcp")
PROTOCOL_VERSION = "2025-03-26"
CLIENT_INFO = {"name": "memoria-demo-agent", "version": "1.0.0"}


class MemoriaError(RuntimeError):
    """Raised when Memoria (or the transport) returns an error."""


def build_request(method: str, params: dict | None, request_id: int | None) -> dict:
    """Build one JSON-RPC 2.0 payload. Notifications have no id."""
    payload: dict = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        payload["params"] = params
    if request_id is not None:
        payload["id"] = request_id
    return payload


def build_tool_call(name: str, arguments: dict, request_id: int) -> dict:
    """Build a tools/call payload for one Memoria tool."""
    return build_request(
        "tools/call", {"name": name, "arguments": arguments}, request_id
    )


def parse_response_body(body: str, content_type: str) -> dict | None:
    """Parse an MCP HTTP response: plain JSON or SSE (text/event-stream).

    Streamable HTTP servers may answer with either. For SSE we take the
    last `data:` event that parses as a JSON-RPC response.
    """
    body = body.strip()
    if not body:
        return None
    if "text/event-stream" in content_type or body.startswith("event:") or "\ndata:" in body:
        result = None
        for line in body.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                data = line[5:].strip()
                if data and data != "[DONE]":
                    try:
                        result = json.loads(data)
                    except json.JSONDecodeError:
                        continue
        return result
    return json.loads(body)


def extract_tool_result(response: dict) -> dict:
    """Pull the tool's structured result out of a tools/call response."""
    if "error" in response:
        err = response["error"]
        raise MemoriaError(f"MCP error {err.get('code')}: {err.get('message')}")
    result = response.get("result") or {}
    if result.get("isError"):
        text = _first_text(result)
        raise MemoriaError(f"Memoria tool error: {text or 'unknown error'}")
    structured = result.get("structuredContent")
    if isinstance(structured, dict) and "result" in structured:
        return structured["result"]
    if isinstance(structured, dict):
        return structured
    text = _first_text(result)
    if text:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {"text": text}
    return result


def _first_text(result: dict) -> str | None:
    for item in result.get("content") or []:
        if isinstance(item, dict) and item.get("type") == "text":
            return item.get("text")
    return None


class MemoriaClient:
    """Minimal MCP client for Memoria's remote server.

    `transport` is injectable for tests: a callable
    (url, payload_dict, headers_dict) -> (status, headers_dict, body_str).
    """

    def __init__(self, api_key: str, endpoint: str = ENDPOINT, transport=None):
        if not api_key:
            raise MemoriaError(
                "MEMORIA_API_KEY is not set. Get a key at "
                "https://www.memoriaagent.site and export it first."
            )
        self.api_key = api_key
        self.endpoint = endpoint
        self.transport = transport or self._http_transport
        self.session_id: str | None = None
        self._next_id = 1
        self._initialized = False

    # -- transport -----------------------------------------------------
    def _http_transport(self, url, payload, headers):
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as resp:
                return resp.status, dict(resp.headers), resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers or {}), exc.read().decode("utf-8", "replace")

    def _headers(self) -> dict:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": f"Bearer {self.api_key}",
            "MCP-Protocol-Version": PROTOCOL_VERSION,
        }
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        return headers

    def _send(self, payload: dict) -> dict | None:
        status, headers, body = self.transport(self.endpoint, payload, self._headers())
        session = headers.get("Mcp-Session-Id") or headers.get("mcp-session-id")
        if session:
            self.session_id = session
        if status >= 400:
            hint = ""
            if status in (401, 403):
                hint = " (check MEMORIA_API_KEY is the full mem_ key)"
            raise MemoriaError(f"HTTP {status} from Memoria{hint}: {body[:300]}")
        return parse_response_body(body, headers.get("Content-Type", ""))

    # -- MCP lifecycle -------------------------------------------------
    def initialize(self) -> dict:
        if self._initialized:
            return {}
        response = self._send(
            build_request(
                "initialize",
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {},
                    "clientInfo": CLIENT_INFO,
                },
                self._take_id(),
            )
        )
        if response and "error" in response:
            err = response["error"]
            raise MemoriaError(f"initialize failed: {err.get('message')}")
        # Required handshake completion; servers may return 202/no body.
        self._send(build_request("notifications/initialized", {}, None))
        self._initialized = True
        return (response or {}).get("result") or {}

    def _take_id(self) -> int:
        request_id = self._next_id
        self._next_id += 1
        return request_id

    def call_tool(self, name: str, arguments: dict):
        self.initialize()
        response = self._send(build_tool_call(name, arguments, self._take_id()))
        if response is None:
            raise MemoriaError(f"Empty response calling {name}")
        return extract_tool_result(response)

    # -- Memoria tools -------------------------------------------------
    def save_memory(self, note: str, reason: str, topic: str = "demo",
                    confidence: str = "high") -> dict:
        return self.call_tool(
            "save_memory",
            {
                "note": note,
                "reason": reason,
                "topic": topic,
                "confidence": confidence,
                "visibility": "private",
            },
        )

    def find_memory(self, query: str, limit: int = 3):
        return self.call_tool("find_memory", {"query": query, "limit": limit})

    def get_receipt(self, memory_id: str) -> dict:
        return self.call_tool("get_receipt", {"memory_id": memory_id})


def make_client() -> MemoriaClient:
    return MemoriaClient(os.environ.get("MEMORIA_API_KEY", ""))


def _print_json(data) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def cmd_save(args) -> int:
    client = make_client()
    result = client.save_memory(args.note, reason=args.reason, topic=args.topic)
    if isinstance(result, dict):
        print(f"Saved. memory_id: {result.get('memory_id')}")
        print(f"Verification: {result.get('verification')}")
        receipt = result.get("receipt") or {}
        if receipt:
            print(f"Receipt: {receipt.get('type')} v{receipt.get('receipt_version')} "
                  f"status={receipt.get('status')}")
            print(f"Content SHA-256: {receipt.get('content_sha256')}")
    _print_json(result)
    return 0


def cmd_recall(args) -> int:
    client = make_client()
    result = client.find_memory(args.query, limit=args.limit)
    memories = result if isinstance(result, list) else [result]
    if not memories:
        print("No matching memory found.")
        return 1
    for memory in memories:
        if isinstance(memory, dict):
            print(f"- [{memory.get('verification')}] {memory.get('note')}")
            print(f"  topic={memory.get('topic')} saved_at={memory.get('saved_at')} "
                  f"memory_id={memory.get('memory_id')}")
    _print_json(result)
    return 0


def cmd_receipt(args) -> int:
    client = make_client()
    result = client.get_receipt(args.memory_id)
    if isinstance(result, dict):
        print(f"Receipt for {result.get('memory_id')}: "
              f"{result.get('type')} v{result.get('receipt_version')} "
              f"status={result.get('status')}")
        print(f"Content SHA-256: {result.get('content_sha256')}")
    _print_json(result)
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Demo agent with restart-proof memory, powered by Memoria."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_save = sub.add_parser("save", help="Save a memory (signed + receipted)")
    p_save.add_argument("note", help="The fact to remember")
    p_save.add_argument("--reason", default="Saved by memoria-demo-agent",
                        help="Why this is worth remembering")
    p_save.add_argument("--topic", default="demo", help="Topic label")
    p_save.set_defaults(func=cmd_save)

    p_recall = sub.add_parser("recall", help="Recall memories matching a query")
    p_recall.add_argument("query", help="What to look for")
    p_recall.add_argument("--limit", type=int, default=3)
    p_recall.set_defaults(func=cmd_recall)

    p_receipt = sub.add_parser("receipt", help="Fetch the signed receipt")
    p_receipt.add_argument("memory_id")
    p_receipt.set_defaults(func=cmd_receipt)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except MemoriaError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
