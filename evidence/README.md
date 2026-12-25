# Receipt evidence — live run, anchored on chain

This folder is the proof that the demo agent ran **live** against
Memoria (not just against mocks): the memory saved by the demo was
signed by Memoria's server and its Merkle root was anchored on chain.

## The anchored memory

| Field | Value |
|---|---|
| Memory ID | `mem-d9d68ca166907db7ef62dd70499d4536` |
| Note | "Demo agent test 23 Dec 2026: staging deploy freezes every Friday at 16:00 UTC. Saved by memoria-demo-agent, recalled after restart." |
| Topic | `ops/deploys` |
| Saved at | `2026-12-23T12:24:04+00:00` |
| Receipt status | `anchored` |
| Content SHA-256 | `80499b70e6ebb4be938540b5a2f68dabec3badb9a444565003ea6aac0a18565c` |
| Server signature | ed25519, signed by `nonso/main` |
| Merkle batch | 8 (seq 124–130, 7 leaves) |
| This memory's leaf | seq 125, index 1 in batch |
| Merkle root | `0x267eb1e584f1b9cd2e21ac6baa459d1454f7dc6389d9cd1a9b26674326ed4719` |
| Anchor network | Robinhood Chain (chain ID 4663) |
| Anchor contract | `0x5448de534d32f4db91cbada42b6971290e9298aa` |
| Anchor tx | `0xae66fab255e26cf87d19087223980d6e2c584b913cc0b2e905b7d61065b72ce5` |
| Anchor block | 144888054 |
| Explorer | https://robinhoodchain.blockscout.com/tx/0xae66fab255e26cf87d19087223980d6e2c584b913cc0b2e905b7d61065b72ce5 |

## Files

- `receipt-mem-d9d68ca166907db7ef62dd70499d4536.json` — the full
  `memoria-receipt` v1 exactly as returned by `get_receipt` after
  anchoring: signed content, content hash, ed25519 server signature,
  salted leaf, Merkle proof, and the on-chain anchor post.
- `verify_receipt.py` — stdlib-only checks you can run right now,
  offline, with no Memoria account:

```bash
python3 evidence/verify_receipt.py
```

It recomputes the content SHA-256 from `signed_content` and checks the
leaf, batch, sequence, proof shape, and anchor tx against the values
above (12 checks).

## Full independent verification

For cryptographic verification beyond this repo's checks — signatures,
leaf hash, Merkle proof folding to the root, and the root on chain —
use Memoria's verifier on the shipped file, as the receipt itself
instructs (`how_to_verify` field):

```bash
memoria-agent receipt verify evidence/receipt-mem-d9d68ca166907db7ef62dd70499d4536.json
```

Or fetch the receipt fresh with your own key (free, no action cost):

```bash
python3 agent.py receipt mem-d9d68ca166907db7ef62dd70499d4536
```

Note: receipt fetch is scoped to the owning account, so the shipped
JSON + explorer link are the public proof; the tx above is checkable
by anyone on the Robinhood Chain explorer.
