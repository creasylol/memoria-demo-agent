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

**No key handy?** Run the whole story offline in seconds — simulated
Memoria server, real restart in a fresh subprocess, plus verification
of the real anchored receipt in [`evidence/`](evidence/README.md):

```bash
python3 demo_offline.py
```

## Measured: with vs without memory

20 facts taught once, 9 restarts, 200 questions (full methodology,
scaling formula and honest limitations in [BENCHMARK.md](BENCHMARK.md);
reproduce with `python3 benchmark.py`):

| Metric | Without memory | With Memoria |
|---|---:|---:|
| First-pass correct | 20/200 (10.0%) | **200/200 (100%)** |
| First-pass errors ("unknown") | 180 | **0** |
| External requests | 180 re-asks to the user | **29 tool calls** (20 saves + 9 recalls) |
| HTTP requests incl. MCP handshake | 180 | **49** |
| User interruptions / chars re-typed | 9 / 8,928 | **0 / 0** |

That's 151 fewer external requests (**83.9% reduction**) and every
first-pass error avoided. Counts are exact for the workload and run
through the real client code against an offline fake transport — live
latency is not claimed; the live run is proven below.

## Live proof: anchored receipt

This agent ran against production Memoria on 23 Dec 2026. The saved
memory `mem-d9d68ca166907db7ef62dd70499d4536` is **anchored**: batch 8,
seq 125, Merkle root
`0x267eb1e584f1b9cd2e21ac6baa459d1454f7dc6389d9cd1a9b26674326ed4719`,
posted on Robinhood Chain in tx
[`0xae66fab2…b72ce5`](https://robinhoodchain.blockscout.com/tx/0xae66fab255e26cf87d19087223980d6e2c584b913cc0b2e905b7d61065b72ce5).
The full signed receipt ships in [`evidence/`](evidence/README.md) —
verify it offline with `python3 evidence/verify_receipt.py`
(12/12 checks, including recomputing the content SHA-256).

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
python3 -m unittest test_agent test_benchmark -v
```

15 tests. Covers JSON-RPC payload building, JSON/SSE response parsing,
the MCP handshake + session header, the full save/recall/receipt flow
against a mocked transport, the exact benchmark counts above, the
offline demo end-to-end, and receipt verification — no network or key
required.

## Security

- The key is read only from `MEMORIA_API_KEY`. Never hardcode it, commit
  it, or paste it into screenshots/chats.
- Memories are saved `private` by default.

## Files

| File | Purpose |
|---|---|
| `agent.py` | MCP client + CLI (`save` / `recall` / `receipt`) |
| `demo.py` | Live: save → fresh-subprocess recall → receipt, narrated |
| `demo_offline.py` | Same story offline (simulated server, no key) + evidence check |
| `benchmark.py` / `BENCHMARK.md` | Measured with-vs-without-memory benchmark |
| `benchmark-results.json` | Committed machine-readable benchmark output |
| `evidence/` | Anchored live receipt JSON, verifier, and proof notes |
| `test_agent.py` / `test_benchmark.py` | Offline tests (15) with mocked transport |
| `VIDEO.md` | Under-2-minute demo video script/storyboard |

## References

- Memoria docs: https://www.memoriaagent.site/docs
- Memoria bounties: https://www.memoriaagent.site/bounties

MIT licensed. Built for the Memoria holder bounties, Demo Agents lane.

*Disclosure: this repo was built with AI assistance (Muse), directed
and reviewed by the submitter; the live run, wallet, and Memoria
account are the submitter's own.*
