#!/usr/bin/env python3
"""End-to-end demo: save -> restart -> recall -> receipt.

Run:  MEMORIA_API_KEY=mem_... python3 demo.py

What happens:
  1. This process saves a memory to Memoria and prints the signed receipt.
  2. This process EXITS its save step and spawns a brand-new Python
     subprocess (fresh interpreter, no shared state, no local files).
  3. The subprocess recalls the memory by query -- proof the fact survived
     a restart because it lives in Memoria.
  4. The receipt is fetched and printed for verification.

Total runtime is a few seconds; designed to be screen-recorded in under
2 minutes including narration pauses.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

from agent import MemoriaClient, MemoriaError

NOTE = "Our staging deploy freezes every Friday at 16:00 UTC."
REASON = "Agreed in the 23 Dec 2026 team standup; demo agent must not forget."
QUERY = "when does our staging deploy freeze?"


def banner(step: str, text: str) -> None:
    print(f"\n{'=' * 64}\n{step}: {text}\n{'=' * 64}", flush=True)


def main() -> int:
    api_key = os.environ.get("MEMORIA_API_KEY", "")
    if not api_key:
        print("Set MEMORIA_API_KEY first (get one at memoriaagent.site).",
              file=sys.stderr)
        return 1

    banner("STEP 1", "Save a memory (this process)")
    client = MemoriaClient(api_key)
    saved = client.save_memory(NOTE, reason=REASON, topic="ops/deploys")
    memory_id = saved.get("memory_id") if isinstance(saved, dict) else None
    print(f"Note:         {NOTE}")
    print(f"memory_id:    {memory_id}")
    print(f"Verification: {saved.get('verification') if isinstance(saved, dict) else '?'}")
    receipt = (saved.get("receipt") or {}) if isinstance(saved, dict) else {}
    if receipt:
        print(f"Receipt:      {receipt.get('type')} v{receipt.get('receipt_version')} "
              f"status={receipt.get('status')}")
        print(f"SHA-256:      {receipt.get('content_sha256')}")

    banner("STEP 2", "Restart: brand-new subprocess, zero shared state")
    print("Spawning: python3 agent.py recall \"...\"  (fresh interpreter)")
    time.sleep(1)
    env = dict(os.environ)  # key passes via environment, never via files
    proc = subprocess.run(
        [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "agent.py"),
         "recall", QUERY, "--limit", "1"],
        env=env, text=True, capture_output=True, timeout=60,
    )
    print(proc.stdout.strip())
    if proc.returncode != 0:
        print(proc.stderr.strip(), file=sys.stderr)
        return proc.returncode

    banner("STEP 3", "Fetch the signed receipt proof")
    if memory_id:
        proof = client.get_receipt(memory_id)
        if isinstance(proof, dict):
            print(f"Receipt:      {proof.get('type')} v{proof.get('receipt_version')} "
                  f"status={proof.get('status')}")
            print(f"SHA-256:      {proof.get('content_sha256')}")
            signature = proof.get("server_signature") or {}
            if signature:
                print(f"Signed:       {signature.get('algorithm')} "
                      f"by {signature.get('signed_by')}")
            print("Status waiting_for_batch is normal: the Merkle anchor "
                  "lands in the next hourly batch; the signature already "
                  "verifies now (memoria-agent receipt verify).")

    banner("DONE", "Saved, restarted, recalled, receipted.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except MemoriaError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
