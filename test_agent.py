#!/usr/bin/env python3
"""Offline unit tests: payload building + response parsing, mocked transport.

Run: python3 -m unittest test_agent -v   (no network, no API key needed)
"""

import json
import unittest

from agent import (
    MemoriaClient,
    MemoriaError,
    build_request,
    build_tool_call,
    extract_tool_result,
    parse_response_body,
)


class PayloadTests(unittest.TestCase):
    def test_tool_call_shape(self):
        payload = build_tool_call("save_memory", {"note": "hi"}, 7)
        self.assertEqual(payload["jsonrpc"], "2.0")
        self.assertEqual(payload["method"], "tools/call")
        self.assertEqual(payload["id"], 7)
        self.assertEqual(payload["params"]["name"], "save_memory")
        self.assertEqual(payload["params"]["arguments"], {"note": "hi"})

    def test_notification_has_no_id(self):
        payload = build_request("notifications/initialized", {}, None)
        self.assertNotIn("id", payload)


class ParsingTests(unittest.TestCase):
    def test_plain_json(self):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "result": {"ok": True}})
        self.assertEqual(parse_response_body(body, "application/json")["result"],
                         {"ok": True})

    def test_sse_takes_last_data_event(self):
        body = ('event: message\n'
                'data: {"jsonrpc":"2.0","method":"ping"}\n\n'
                'event: message\n'
                'data: {"jsonrpc":"2.0","id":2,"result":{"done":true}}\n\n')
        parsed = parse_response_body(body, "text/event-stream")
        self.assertEqual(parsed["result"], {"done": True})

    def test_empty_body(self):
        self.assertIsNone(parse_response_body("", "application/json"))

    def test_extract_structured_result(self):
        response = {"result": {"structuredContent": {"result": {"a": 1}}}}
        self.assertEqual(extract_tool_result(response), {"a": 1})

    def test_extract_text_json(self):
        response = {"result": {"content": [
            {"type": "text", "text": json.dumps({"memory_id": "mem-x"})}]}}
        self.assertEqual(extract_tool_result(response), {"memory_id": "mem-x"})

    def test_extract_error_raises(self):
        with self.assertRaises(MemoriaError):
            extract_tool_result({"error": {"code": -32602, "message": "bad"}})


class MockedClientTests(unittest.TestCase):
    def make_client(self):
        self.sent = []

        def transport(url, payload, headers):
            self.sent.append((url, payload, headers))
            method = payload["method"]
            if method == "initialize":
                return 200, {"Content-Type": "application/json",
                             "Mcp-Session-Id": "sess-123"}, json.dumps(
                    {"jsonrpc": "2.0", "id": payload["id"],
                     "result": {"protocolVersion": "2025-03-26"}})
            if method == "notifications/initialized":
                return 202, {}, ""
            name = payload["params"]["name"]
            results = {
                "save_memory": {"memory_id": "mem-test", "verification": "verified"},
                "find_memory": [{"note": "n", "verification": "verified"}],
                "get_receipt": {"type": "memoria-receipt", "status": "waiting_for_batch"},
            }
            return 200, {"Content-Type": "application/json"}, json.dumps(
                {"jsonrpc": "2.0", "id": payload["id"], "result": {
                    "structuredContent": {"result": results[name]}}})

        return MemoriaClient("mem_test_key", transport=transport)

    def test_save_recall_receipt_flow(self):
        client = self.make_client()
        saved = client.save_memory("note", reason="r", topic="t")
        self.assertEqual(saved["memory_id"], "mem-test")
        found = client.find_memory("note?")
        self.assertEqual(found[0]["verification"], "verified")
        receipt = client.get_receipt("mem-test")
        self.assertEqual(receipt["type"], "memoria-receipt")

    def test_handshake_once_and_session_header(self):
        client = self.make_client()
        client.save_memory("a", reason="r")
        client.find_memory("a?")
        methods = [p["method"] for _, p, _ in self.sent]
        self.assertEqual(methods.count("initialize"), 1)
        self.assertIn("notifications/initialized", methods)
        tool_headers = [h for _, p, h in self.sent if p["method"] == "tools/call"]
        self.assertTrue(all(h.get("Mcp-Session-Id") == "sess-123"
                            for h in tool_headers))
        self.assertTrue(all(h["Authorization"] == "Bearer mem_test_key"
                            for _, _, h in self.sent))

    def test_missing_key_rejected(self):
        with self.assertRaises(MemoriaError):
            MemoriaClient("")


if __name__ == "__main__":
    unittest.main()
