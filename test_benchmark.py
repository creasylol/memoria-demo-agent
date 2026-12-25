#!/usr/bin/env python3
"""Offline tests pinning the benchmark counts and offline demo.

Run: python3 -m unittest test_benchmark -v   (no network, no API key)
"""

import subprocess
import sys
import unittest

from benchmark import run_benchmark


class BenchmarkCountTests(unittest.TestCase):
    def test_headline_workload_counts(self):
        r = run_benchmark(n_facts=20, sessions=10)
        w, wo = r["with_memoria"], r["without_memory"]
        self.assertEqual(r["workload"]["total_questions"], 200)
        # With Memoria: perfect first-pass recall after every restart.
        self.assertEqual(w["first_pass_correct"], 200)
        self.assertEqual(w["first_pass_errors"], 0)
        self.assertEqual(w["first_pass_accuracy_pct"], 100.0)
        self.assertEqual(w["tool_calls_by_name"],
                         {"save_memory": 20, "find_memory": 9})
        self.assertEqual(w["external_requests_tool_calls"], 29)
        # 29 tool calls + 2 handshake requests x 10 fresh clients.
        self.assertEqual(w["http_requests_incl_handshake"], 49)
        self.assertEqual(w["user_interruptions"], 0)
        # Without memory: only the teach session answers correctly.
        self.assertEqual(wo["first_pass_correct"], 20)
        self.assertEqual(wo["first_pass_errors"], 180)
        self.assertEqual(wo["first_pass_accuracy_pct"], 10.0)
        self.assertEqual(wo["external_requests_tool_calls"], 180)
        self.assertEqual(wo["user_interruptions"], 9)
        self.assertEqual(wo["chars_retyped_by_user"], 8928)
        # Delta.
        self.assertEqual(r["delta"]["external_requests_saved"], 151)
        self.assertEqual(r["delta"]["external_requests_reduction_pct"], 83.9)
        self.assertEqual(r["delta"]["first_pass_errors_avoided"], 180)

    def test_scaling_formula(self):
        # 50 facts x 20 sessions: baseline (S-1)*F re-asks,
        # with-memory F saves + (S-1) recalls.
        r = run_benchmark(n_facts=50, sessions=20)
        self.assertEqual(
            r["without_memory"]["external_requests_tool_calls"], 950)
        self.assertEqual(
            r["with_memoria"]["external_requests_tool_calls"], 69)
        self.assertEqual(r["with_memoria"]["first_pass_errors"], 0)


class OfflineDemoTests(unittest.TestCase):
    def test_demo_offline_passes(self):
        proc = subprocess.run(
            [sys.executable, "demo_offline.py"],
            text=True, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PASS: saved, restarted, recalled", proc.stdout)
        self.assertIn("mem-d9d68ca166907db7ef62dd70499d4536", proc.stdout)

    def test_verify_receipt_passes(self):
        proc = subprocess.run(
            [sys.executable, "evidence/verify_receipt.py"],
            text=True, capture_output=True, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("12/12 checks passed", proc.stdout)


if __name__ == "__main__":
    unittest.main()
