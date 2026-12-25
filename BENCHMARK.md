# Benchmark — what persistent memory saves, measured

**Claim:** an agent with Memoria answers correctly after a restart
without re-asking the user. This page puts countable numbers on that
claim instead of asserting it.

## Headline result (20 facts, 10 sessions, 200 questions)

| Metric | Without memory | With Memoria |
|---|---:|---:|
| First-pass correct answers | 20/200 | **200/200** |
| First-pass accuracy | 10.0% | **100.0%** |
| First-pass errors ("unknown") | 180 | **0** |
| External requests | 180 clarification re-asks | **29 tool calls** (20 `save_memory` + 9 `find_memory`) |
| HTTP requests incl. MCP handshake | 180 | **49** |
| User interruptions (re-teach sessions) | 9 | **0** |
| Characters the user must re-type | 8,928 | **0** |

External requests fall by **151 (83.9%)**; even counting every MCP
handshake HTTP request, the with-memory agent makes 131 fewer requests
than the re-asking baseline. All 180 first-pass errors and all 9
re-teach interruptions are avoided.

Reproduce it (offline, no API key, seconds):

```bash
python3 benchmark.py            # table above
python3 benchmark.py --json     # machine-readable; committed as benchmark-results.json
python3 benchmark.py --facts 50 --sessions 20   # scale it yourself
```

## Methodology

- **Workload:** 20 operational facts are taught in session 1. The agent
  restarts 9 times; in each of the 10 sessions it is asked all 20
  questions and must answer on the first pass (200 questions total).
- **With Memoria:** session 1 saves each fact through the real
  `MemoriaClient` code path (`save_memory` ×20). Each restart builds a
  brand-new client (empty context, no local state) and makes **one**
  `find_memory(limit=20)` call to recall the set. Answers are checked
  exactly against the taught facts.
- **Without memory:** a restart has empty context, so every question is
  a first-pass "unknown" error, and recovering costs one clarification
  request to the user per fact plus re-typing the fact. Session 1 (just
  taught, still in context) answers correctly in both arms — the gap is
  purely the cost of forgetting across restarts.
- **Counting:** the fake transport counts every HTTP request the real
  client emits, including the MCP `initialize` +
  `notifications/initialized` handshake per fresh client (that's why
  HTTP requests, 49, exceed tool calls, 29). Nothing is estimated:
  `test_benchmark.py` pins these counts.

## Why the gap grows

For `F` facts and `S` sessions:

- Without memory: `(S-1) × F` errors and re-asks — linear in both.
- With Memoria: `F` saves once + `(S-1)` recalls — the saves amortise.

At 50 facts × 20 sessions the baseline needs 950 re-asks; the
with-memory agent needs 69 tool calls. Run it and check.

## Honest limitations

- **Offline fake transport.** The benchmark runs against an in-process
  stand-in for Memoria's MCP server so anyone can reproduce it without
  a key or credits. Request/error counts are exact for this workload
  and go through the real client code, but **live Memoria latency,
  semantic-search ranking quality, and credit cost are not measured
  here**. Recall is modelled as returning the saved set for
  `limit=20`; a real deployment with thousands of memories would
  recall per-topic subsets.
- **Baseline definition.** "Without memory" means no persistence at
  all (the default for a stateless agent session). An agent with a
  local file would do better on one machine — and still fail across
  machines, teammates, and audit requirements, which is where signed,
  shared memory (see `evidence/`) earns its keep.
- **Live proof is separate.** That this agent really saves, recalls
  after a restart, and gets a signed, on-chain-anchored receipt from
  the production Memoria service is proven in
  [`evidence/`](evidence/README.md) — memory
  `mem-d9d68ca166907db7ef62dd70499d4536`, batch 8, seq 125, anchor tx
  `0xae66fab255e26cf87d19087223980d6e2c584b913cc0b2e905b7d61065b72ce5`.
