#!/usr/bin/env python3
"""Before/after benchmark: agent with Memoria vs agent without memory.

Question this answers: what does persistent memory actually save, in
countable units, when an agent restarts?

Workload (deterministic, offline):
  * FACTS operational facts are taught in session 1.
  * The agent then restarts (sessions 2..N). In every session it is asked
    all FACTS questions and must answer on the first pass.
  * WITH memory: session 1 saves each fact via the real MemoriaClient
    code path (save_memory). Each restart creates a brand-new client and
    makes ONE find_memory call (limit=FACTS) to recall the set.
  * WITHOUT memory: a restart has empty context, so every question is a
    first-pass "unknown" error and the user must be re-asked / re-teach
    every fact (one clarification request + re-typed characters per fact).

Transport: an in-process fake Memoria server (FakeMemoriaTransport) so the
benchmark runs anywhere with no API key and no network. It counts every
HTTP request (including the MCP initialize handshake) and every tool call
the real client makes. It does NOT measure live Memoria latency -- the
live save/recall/receipt run is proven separately in evidence/.

Run:
  python3 benchmark.py              # human-readable table
  python3 benchmark.py --json       # machine-readable results
  python3 benchmark.py --facts 50 --sessions 20
"""

from __future__ import annotations

import argparse
import json
import time

from agent import MemoriaClient

FACTS = [
    "Staging deploy freezes every Friday at 16:00 UTC.",
    "Production database is Postgres 16 in eu-west-1.",
    "On-call rotation changes every Monday at 09:00 UTC.",
    "The API rate limit is 600 requests per minute per key.",
    "Backups run nightly at 02:30 UTC and keep 30 days.",
    "The billing webhook retries 5 times with exponential backoff.",
    "Feature flag new_checkout is enabled for 10 percent of users.",
    "The support SLA for P1 incidents is 1 hour.",
    "Deploys require two approvals on the main branch.",
    "The cache TTL for product pages is 300 seconds.",
    "Logs are retained for 90 days in cold storage.",
    "The mobile app minimum supported version is 4.2.0.",
    "Database migrations run before the app deploy step.",
    "The status page is updated by the incident commander.",
    "API keys rotate every 90 days.",
    "The load balancer health check path is /healthz.",
    "Error budget alerts fire at 50 percent monthly burn.",
    "The data warehouse sync runs every 6 hours.",
    "Customer data exports are approved by the DPO.",
    "The staging environment resets every Sunday at midnight UTC.",
]


class FakeMemoriaTransport:
    """In-process stand-in for Memoria's MCP server.

    Implements initialize / notifications/initialized / tools/call for
    save_memory, find_memory and get_receipt, and counts requests.
    `store` is the server-side memory: it survives client restarts,
    exactly like the real service, and is never visible to a client
    except through find_memory.
    """

    def __init__(self, store: list | None = None):
        self.store = store if store is not None else []
        self.http_requests = 0
        self.tool_calls: dict[str, int] = {}

    # -- server side ---------------------------------------------------
    def _tool(self, name: str, args: dict):
        self.tool_calls[name] = self.tool_calls.get(name, 0) + 1
        if name == "save_memory":
            memory_id = f"mem-bench-{len(self.store) + 1:04d}"
            self.store.append({
                "memory_id": memory_id,
                "note": args["note"],
                "topic": args.get("topic", "demo"),
                "verification": "verified",
            })
            return {"memory_id": memory_id, "verification": "verified",
                    "receipt": {"type": "memoria-receipt",
                                "receipt_version": 1,
                                "status": "waiting_for_batch"}}
        if name == "find_memory":
            limit = int(args.get("limit", 3))
            return list(self.store[:limit])
        if name == "get_receipt":
            return {"type": "memoria-receipt", "receipt_version": 1,
                    "memory_id": args["memory_id"],
                    "status": "waiting_for_batch"}
        raise ValueError(f"unknown tool {name}")

    # -- transport callable: (url, payload, headers) -> (status, headers, body)
    def __call__(self, url, payload, headers):
        self.http_requests += 1
        method = payload.get("method")
        if method == "initialize":
            return 200, {"Content-Type": "application/json",
                         "Mcp-Session-Id": "bench-session"}, json.dumps(
                {"jsonrpc": "2.0", "id": payload["id"],
                 "result": {"protocolVersion": "2025-03-26"}})
        if method == "notifications/initialized":
            return 202, {}, ""
        if method == "tools/call":
            result = self._tool(payload["params"]["name"],
                                payload["params"]["arguments"])
            return 200, {"Content-Type": "application/json"}, json.dumps(
                {"jsonrpc": "2.0", "id": payload["id"], "result": {
                    "structuredContent": {"result": result}}})
        return 400, {"Content-Type": "application/json"}, json.dumps(
            {"jsonrpc": "2.0", "id": payload.get("id"),
             "error": {"code": -32601, "message": f"unknown method {method}"}})


def run_with_memory(facts: list[str], sessions: int) -> dict:
    """Teach once (save), then recall after every restart (fresh client)."""
    server = FakeMemoriaTransport()
    correct = errors = 0
    start = time.perf_counter()
    for session in range(sessions):
        client = MemoriaClient("offline-benchmark-key", transport=server)
        if session == 0:
            for fact in facts:
                client.save_memory(fact, reason="benchmark fact",
                                   topic="benchmark/ops")
            correct += len(facts)  # just taught, in context
        else:
            recalled = client.find_memory("benchmark operational facts",
                                          limit=len(facts))
            notes = {m["note"] for m in recalled}
            correct += sum(1 for f in facts if f in notes)
            errors += sum(1 for f in facts if f not in notes)
    wall_ms = (time.perf_counter() - start) * 1000
    tool_calls = sum(server.tool_calls.values())
    return {
        "first_pass_correct": correct,
        "first_pass_errors": errors,
        "external_requests_tool_calls": tool_calls,
        "http_requests_incl_handshake": server.http_requests,
        "tool_calls_by_name": dict(server.tool_calls),
        "user_interruptions": 0,
        "chars_retyped_by_user": 0,
        "wall_time_ms_fake_transport": round(wall_ms, 2),
    }


def run_without_memory(facts: list[str], sessions: int) -> dict:
    """No persistent memory: every restart forgets, user must re-teach."""
    correct = errors = clarifications = chars = interruptions = 0
    start = time.perf_counter()
    for session in range(sessions):
        if session == 0:
            correct += len(facts)  # just taught, in context
        else:
            interruptions += 1
            errors += len(facts)          # first pass: "unknown"
            clarifications += len(facts)  # one re-ask per fact
            chars += sum(len(f) for f in facts)  # user re-types them
    wall_ms = (time.perf_counter() - start) * 1000
    return {
        "first_pass_correct": correct,
        "first_pass_errors": errors,
        "external_requests_tool_calls": clarifications,
        "http_requests_incl_handshake": clarifications,
        "tool_calls_by_name": {},
        "user_interruptions": interruptions,
        "chars_retyped_by_user": chars,
        "wall_time_ms_fake_transport": round(wall_ms, 2),
    }


def run_benchmark(n_facts: int = 20, sessions: int = 10) -> dict:
    facts = (FACTS * ((n_facts // len(FACTS)) + 1))[:n_facts]
    # De-duplicate while keeping count: suffix repeats so recall is exact.
    seen: dict[str, int] = {}
    unique = []
    for fact in facts:
        seen[fact] = seen.get(fact, 0) + 1
        unique.append(fact if seen[fact] == 1 else f"{fact} (copy {seen[fact]})")
    total_questions = n_facts * sessions
    with_m = run_with_memory(unique, sessions)
    without = run_without_memory(unique, sessions)
    for result in (with_m, without):
        result["first_pass_accuracy_pct"] = round(
            100 * result["first_pass_correct"] / total_questions, 1)
    req_with = with_m["external_requests_tool_calls"]
    req_without = without["external_requests_tool_calls"]
    return {
        "workload": {
            "facts": n_facts,
            "sessions_incl_teach_session": sessions,
            "restarts": sessions - 1,
            "total_questions": total_questions,
            "transport": "offline fake Memoria server; real MemoriaClient "
                         "code path; live latency not measured",
        },
        "with_memoria": with_m,
        "without_memory": without,
        "delta": {
            "external_requests_saved": req_without - req_with,
            "external_requests_reduction_pct": round(
                100 * (req_without - req_with) / req_without, 1)
            if req_without else 0.0,
            "http_requests_saved_vs_clarifications":
                without["http_requests_incl_handshake"]
                - with_m["http_requests_incl_handshake"],
            "first_pass_errors_avoided":
                without["first_pass_errors"] - with_m["first_pass_errors"],
            "user_interruptions_avoided":
                without["user_interruptions"] - with_m["user_interruptions"],
            "chars_retyped_avoided": without["chars_retyped_by_user"],
        },
    }


def print_table(r: dict) -> None:
    w, wo, d, load = (r["with_memoria"], r["without_memory"],
                      r["delta"], r["workload"])
    print(f"Workload: {load['facts']} facts, {load['sessions_incl_teach_session']} "
          f"sessions ({load['restarts']} restarts), "
          f"{load['total_questions']} questions")
    print(f"{'Metric':<44}{'Without memory':>16}{'With Memoria':>16}")
    rows = [
        ("First-pass correct answers",
         f"{wo['first_pass_correct']}/{load['total_questions']}",
         f"{w['first_pass_correct']}/{load['total_questions']}"),
        ("First-pass accuracy",
         f"{wo['first_pass_accuracy_pct']}%", f"{w['first_pass_accuracy_pct']}%"),
        ("First-pass errors (unknown answers)",
         wo["first_pass_errors"], w["first_pass_errors"]),
        ("External requests (clarifications vs tool calls)",
         wo["external_requests_tool_calls"], w["external_requests_tool_calls"]),
        ("HTTP requests incl. MCP handshake",
         wo["http_requests_incl_handshake"], w["http_requests_incl_handshake"]),
        ("User interruptions (re-teach sessions)",
         wo["user_interruptions"], w["user_interruptions"]),
        ("Characters user must re-type",
         wo["chars_retyped_by_user"], w["chars_retyped_by_user"]),
    ]
    for label, a, b in rows:
        print(f"{label:<44}{a:>16}{b:>16}")
    print(f"\nTool calls with Memoria: {w['tool_calls_by_name']}")
    print(f"External requests: {d['external_requests_saved']} fewer "
          f"({d['external_requests_reduction_pct']}% reduction); "
          f"errors avoided: {d['first_pass_errors_avoided']}; "
          f"interruptions avoided: {d['user_interruptions_avoided']}")
    print("Note: offline fake transport -- counts are exact for this "
          "workload,\nlive Memoria latency is not measured here. "
          "See BENCHMARK.md and evidence/.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--facts", type=int, default=20)
    parser.add_argument("--sessions", type=int, default=10)
    parser.add_argument("--json", action="store_true",
                        help="print machine-readable JSON instead of a table")
    args = parser.parse_args()
    if args.facts < 1 or args.sessions < 2:
        parser.error("--facts must be >= 1 and --sessions >= 2")
    results = run_benchmark(args.facts, args.sessions)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        print_table(results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
