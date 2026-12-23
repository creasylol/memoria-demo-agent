# Demo video script (< 2 minutes)

Format: screen recording of a terminal, large font, dark theme.
Total target runtime: ~90 seconds. No API key visible at any point
(export it before recording; never `echo` it).

## Storyboard

**0:00–0:10 — Hook**
On screen: repo README title / empty terminal.
Narration: "Most AI agents forget everything when the session ends.
This one remembers — across a full restart — using Memoria."

**0:10–0:25 — Setup**
On screen: `ls` showing agent.py / demo.py, then:
`export MEMORIA_API_KEY=...` (pre-exported; show the command with the
value blurred or typed as `mem_...`).
Narration: "Zero dependencies, Python standard library only. It talks
to Memoria's MCP server over HTTPS. Key goes in an environment
variable, never in code."

**0:25–0:50 — Save**
On screen: `python3 demo.py` — STEP 1 banner, note saved,
`memory_id`, `Verification: verified`, receipt + SHA-256 printed.
Narration: "Step one: the agent saves a fact — our staging deploy
freezes Fridays at 16:00 UTC. Memoria signs it and returns a verified
receipt with a content hash."

**0:50–1:15 — Restart + recall (the money shot)**
On screen: STEP 2 banner; a brand-new subprocess spawns and recalls
the note with verification status.
Narration: "Step two is the point: a brand-new process. No shared
memory, no files, nothing local. It asks Memoria — and the fact comes
back, verified. The agent remembered because Memoria did."

**1:15–1:35 — Receipt proof**
On screen: STEP 3 — receipt type, status, SHA-256, ed25519 signature.
Narration: "Step three: the signed receipt. Anyone can verify this
independently — the Merkle anchor lands in the next hourly batch."

**1:35–1:50 — Close**
On screen: DONE banner, then repo URL.
Narration: "Save, restart, recall, receipt. Code is open source, MIT,
link in the submission. Built on Memoria."

## Recording checklist
- [ ] Terminal font large enough to read memory_id + verified
- [ ] MEMORIA_API_KEY exported before recording, never displayed
- [ ] Fresh note each take (avoid duplicate-memory confusion)
- [ ] Pause ~1s on STEP banners for readability
- [ ] Export MP4, under 2:00, link in submission issue
