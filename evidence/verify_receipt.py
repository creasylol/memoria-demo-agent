#!/usr/bin/env python3
"""Verify the shipped anchored receipt, stdlib only, no network.

  python3 evidence/verify_receipt.py

Checks that can be done without Memoria: the content SHA-256 recomputes
from signed_content, the leaf carries the same hash/memory_id, the
anchor batch/sequence/tx match the submission, and a Merkle proof of
the expected shape is present. For full independent verification
(signatures, Merkle root, on-chain root) use Memoria's own verifier:
`memoria-agent receipt verify <file>` -- see README.md in this folder.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys

EXPECTED = {
    "memory_id": "mem-d9d68ca166907db7ef62dd70499d4536",
    "status": "anchored",
    "batch": 8,
    "seq": 125,
    "tx": "0xae66fab255e26cf87d19087223980d6e2c584b913cc0b2e905b7d61065b72ce5",
}


def main() -> int:
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        f"receipt-{EXPECTED['memory_id']}.json")
    with open(path, encoding="utf-8") as fh:
        r = json.load(fh)

    checks = []
    digest = hashlib.sha256(r["signed_content"].encode()).hexdigest()
    checks.append(("content SHA-256 recomputes from signed_content",
                   digest == r["content_sha256"]))
    checks.append(("memory_id matches submission",
                   r["memory_id"] == EXPECTED["memory_id"]))
    checks.append(("status is anchored", r["status"] == EXPECTED["status"]))
    checks.append(("leaf seq is 125",
                   r["leaf"]["data"]["seq"] == EXPECTED["seq"]))
    checks.append(("leaf memory_id and content hash match receipt",
                   r["leaf"]["data"]["memory_id"] == r["memory_id"]
                   and r["leaf"]["data"]["content_sha256"]
                   == r["content_sha256"]))
    checks.append(("anchor batch is 8",
                   r["anchor"]["batch"] == EXPECTED["batch"]))
    checks.append(("seq 125 is inside batch range "
                   f"{r['anchor']['first_seq']}-{r['anchor']['last_seq']}",
                   r["anchor"]["first_seq"] <= EXPECTED["seq"]
                   <= r["anchor"]["last_seq"]))
    checks.append(("Merkle proof present (3 steps)",
                   len(r["anchor"]["proof"]) == 3))
    post = r["anchor"]["posts"][0]
    checks.append(("anchor tx matches submission", post["tx"] == EXPECTED["tx"]))
    checks.append(("anchor post status is posted", post["status"] == "posted"))
    checks.append(("explorer URL contains the tx",
                   EXPECTED["tx"] in post["explorer"]))
    checks.append(("ed25519 server signature present",
                   r["server_signature"]["algorithm"] == "ed25519"
                   and bool(r["server_signature"]["signature"])))

    failed = 0
    for label, ok in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {label}")
        failed += 0 if ok else 1
    print(f"\n{len(checks) - failed}/{len(checks)} checks passed")
    print(f"Explorer: {post['explorer']}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
