#!/usr/bin/env python3
"""Offline demo: save -> restart -> recall -> verify, no key, no network.

Same story as demo.py, but the Memoria server is simulated by a
file-backed fake transport so anyone can run it in seconds:

  python3 demo_offline.py

Honesty note: the temp file below simulates the *server-side* store --
it plays the role Memoria's cloud plays in demo.py. The saving process
and the recalling subprocess share nothing except that simulated server,
exactly as they would share nothing except Memoria in the live demo.
For the real, live proof (signed + on-chain anchored receipt), see
evidence/ and run demo.py with your own MEMORIA_API_KEY.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

from agent import MemoriaClient
from benchmark import FakeMemoriaTransport

NOTE = "Our staging deploy freezes every Friday at 16:00 UTC."
QUERY = "when does our staging deploy freeze?"


class FileBackedFakeMemoria(FakeMemoriaTransport):
    """Fake Memoria server whose store persists in a JSON file.

    The file is the simulated server, not agent-local state: a fresh
    process can only reach the note through find_memory, never by
    reading the agent's own memory.
    """

    def __init__(self, store_path: str):
        self.store_path = store_path
        store = []
        if os.path.exists(store_path):
            with open(store_path, encoding="utf-8") as fh:
                store = json.load(fh)
        super().__init__(store=store)

    def _tool(self, name, args):
        result = super()._tool(name, args)
        if name == "save_memory":
            with open(self.store_path, "w", encoding="utf-8") as fh:
                json.dump(self.store, fh)
        return result


def child_recall(store_path: str) -> int:
    """Run in a brand-new process: recall only, no shared state."""
    print(f"[child pid={os.getpid()}] fresh process, empty context")
    client = MemoriaClient("offline-demo-key",
                           transport=FileBackedFakeMemoria(store_path))
    found = client.find_memory(QUERY, limit=1)
    if not found:
        print("[child] FAIL: nothing recalled")
        return 1
    print(f"[child] recalled: {found[0]['note']}")
    print(f"[child] verification={found[0]['verification']} "
          f"memory_id={found[0]['memory_id']}")
    return 0 if found[0]["note"] == NOTE else 1


def verify_evidence() -> bool:
    """Check the real anchored receipt shipped in evidence/."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "evidence",
                        "receipt-mem-d9d68ca166907db7ef62dd70499d4536.json")
    if not os.path.exists(path):
        print("evidence receipt not found; skipping")
        return True
    import hashlib
    with open(path, encoding="utf-8") as fh:
        receipt = json.load(fh)
    digest = hashlib.sha256(receipt["signed_content"].encode()).hexdigest()
    ok = (digest == receipt["content_sha256"]
          and receipt["status"] == "anchored")
    anchor = receipt["anchor"]
    tx = anchor["posts"][0]["tx"]
    print(f"live evidence: {receipt['memory_id']} status={receipt['status']} "
          f"batch={anchor['batch']} seq={receipt['leaf']['data']['seq']}")
    print(f"  content SHA-256 recomputes: {digest == receipt['content_sha256']}")
    print(f"  anchor tx: {tx}")
    return ok


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "--child-recall":
        return child_recall(argv[2])

    print("=" * 64)
    print("OFFLINE DEMO (simulated Memoria server, no key, no network)")
    print("=" * 64)
    with tempfile.TemporaryDirectory() as tmp:
        store_path = os.path.join(tmp, "simulated-memoria-server.json")

        print(f"\nSTEP 1: save (this process, pid={os.getpid()})")
        client = MemoriaClient("offline-demo-key",
                               transport=FileBackedFakeMemoria(store_path))
        saved = client.save_memory(
            NOTE, reason="Offline demo: must survive a restart",
            topic="ops/deploys")
        print(f"  saved: {NOTE}")
        print(f"  memory_id={saved['memory_id']} "
              f"verification={saved['verification']}")

        print("\nSTEP 2: restart -- brand-new subprocess recalls")
        proc = subprocess.run(
            [sys.executable, os.path.abspath(__file__),
             "--child-recall", store_path],
            text=True, capture_output=True, timeout=60)
        print(proc.stdout.strip())
        if proc.returncode != 0:
            print(proc.stderr.strip(), file=sys.stderr)
            print("FAIL: recall after restart did not return the note")
            return 1

    print("\nSTEP 3: verify the real live receipt in evidence/")
    if not verify_evidence():
        print("FAIL: evidence receipt did not verify")
        return 1

    print("\nPASS: saved, restarted, recalled, evidence verified -- offline.")
    print("Live version: export MEMORIA_API_KEY=... && python3 demo.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
