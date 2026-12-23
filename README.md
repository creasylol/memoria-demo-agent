# Memoria Demo Agent — an agent that remembers across restarts

A tiny, dependency-free Python agent that saves a memory to
[Memoria](https://www.memoriaagent.site), **restarts as a brand-new
process**, recalls the memory, and prints the signed receipt proof.

Most agents forget everything when the session ends. This one doesn't —
because its memory lives in Memoria: shared, signed, permissioned memory
for AI agents, reached over MCP.

## Quick start

```bash
# 1. Get a free Memoria API key at https://www.memoriaagent.site
#    (the emailed link shows your mem_ key once — save it)
export MEMORIA_API_KEY="mem_your_key_here"

# 2. Run the full demo: save -> restart -> recall -> receipt
python3 demo.py
```

That's it. Python 3.9+, standard library only, nothing to install.

## CLI

```bash
python3 agent.py save "Our staging deploy freezes every Friday at 16:00 UTC"
python3 agent.py recall "when does our staging deploy freeze?"
python3 agent.py receipt mem-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- `save` stores the note with a reason and topic, and prints the
  `memory_id`, verification status, and signed receipt.
- `recall` searches Memoria — run it in a fresh terminal/process to prove
  nothing local is carrying the fact.
- `receipt` fetches the `memoria-receipt` proof: content SHA-256,
  ed25519 server signature, and (after the next hourly batch) the Merkle
  anchor. Verify independently with `memoria-agent receipt verify`.

## How it works

```
demo.py ──save_memory──▶  Memoria MCP server (HTTPS, JSON-RPC)
   │                      https://www.memoriaagent.site/mcp
   ├─ spawns fresh subprocess: agent.py recall ──find_memory──▶ Memoria
   └─ get_receipt ──▶ signed proof printed
```

- **Transport:** MCP Streamable HTTP — JSON-RPC 2.0 POSTs with
  `Authorization: Bearer <key>`, handling both plain-JSON and
  `text/event-stream` (SSE) responses, plus the `initialize` handshake
  and `Mcp-Session-Id` tracking. Implemented in ~150 lines of stdlib
  (`urllib`), no SDK needed.
- **No local state:** the agent writes no files. The recall subprocess
  shares nothing with the saving process except the API key in the
  environment — the memory genuinely comes back from Memoria.
- **Receipts:** every save returns a signed receipt. Right after saving,
  status is `waiting_for_batch`; the Merkle proof anchors in the next
  hourly batch. The signature verifies immediately.

## Costs

`save_memory` / `find_memory`: 1 action each. `get_receipt`: free.
1 credit = 2 actions, and new accounts get starter credits, so the demo
runs free.

## Tests (offline, mocked transport)

```bash
python3 -m unittest test_agent -v
```

Covers JSON-RPC payload building, JSON/SSE response parsing, the MCP
handshake + session header, and the full save/recall/receipt flow against
a mocked transport — no network or key required.

## Security

- The key is read only from `MEMORIA_API_KEY`. Never hardcode it, commit
  it, or paste it into screenshots/chats.
- Memories are saved `private` by default.

## Files

| File | Purpose |
|---|---|
| `agent.py` | MCP client + CLI (`save` / `recall` / `receipt`) |
| `demo.py` | Save → fresh-subprocess recall → receipt, narrated |
| `test_agent.py` | Offline unit tests with mocked transport |
| `VIDEO.md` | Under-2-minute demo video script/storyboard |

## References

- Memoria docs: https://www.memoriaagent.site/docs
- Memoria bounties: https://www.memoriaagent.site/bounties

MIT licensed. Built for the Memoria holder bounties, Demo Agents lane.
