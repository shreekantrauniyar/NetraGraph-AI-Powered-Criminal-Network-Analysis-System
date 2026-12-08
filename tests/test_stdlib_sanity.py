"""Standard-library-only sanity checks for NetraGraph synthetic data & SQLite DB.

Runs with zero third-party packages:
    python3 tests/test_stdlib_sanity.py
"""

from __future__ import annotations

import csv
import json
import sqlite3
import unittest
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "netragraph.db"


class TestStdlibSanity(unittest.TestCase):
    """Verify CSV schemas, SQLite row counts, ground truth, and planted signals."""

    def test_csv_schemas_and_sqlite_counts(self) -> None:
        expected_schemas = {
            "persons.csv": (
                250,
                ["person_id", "name", "aliases", "age", "area", "city", "occupation", "primary_phone", "primary_account", "upi_id", "vehicle_plate", "is_synthetic"],
            ),
            "cdr.csv": (
                8000,
                ["call_id", "caller_id", "caller_number", "receiver_id", "receiver_number", "timestamp", "duration_sec", "tower_location", "tower_city", "tower_lat", "tower_lon", "imei"],
            ),
            "transactions.csv": (
                3000,
                ["txn_id", "from_account", "from_person_id", "to_account", "to_person_id", "amount", "timestamp", "mode", "remarks"],
            ),
            "fir_reports.csv": (
                60,
                ["fir_id", "case_number", "date", "police_station", "city", "event_type", "ipc_bns_section", "report_text"],
            ),
            "social_media.csv": (
                150,
                ["post_id", "platform", "handle", "person_id", "timestamp", "content", "mentioned_handles", "linked_phone", "city"],
            ),
            "criminal_history.csv": (
                65,
                ["record_id", "person_id", "case_number", "year", "ipc_bns_section", "offense_category", "status", "co_accused_ids", "police_station"],
            ),
        }

        self.assertTrue(DB_PATH.exists(), "SQLite database data/netragraph.db must exist")
        conn = sqlite3.connect(str(DB_PATH))
        try:
            for fname, (expected_rows, expected_cols) in expected_schemas.items():
                fpath = DATA_DIR / fname
                self.assertTrue(fpath.exists(), f"Missing {fname}")
                with fpath.open(encoding="utf-8") as f:
                    reader = csv.reader(f)
                    header = next(reader)
                    rows = list(reader)
                self.assertEqual(header, expected_cols, f"Schema mismatch in {fname}")
                self.assertEqual(len(rows), expected_rows, f"Row count mismatch in {fname}")

                table_name = fname[:-4]
                db_count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
                self.assertEqual(db_count, expected_rows, f"SQLite row mismatch in {table_name}")
        finally:
            conn.close()

    def test_ground_truth_ring_and_planted_signals(self) -> None:
        gt_path = DATA_DIR / "ground_truth_ring.json"
        self.assertTrue(gt_path.exists(), "ground_truth_ring.json must exist")
        gt = json.loads(gt_path.read_text(encoding="utf-8"))
        self.assertEqual(len(gt), 15, "Planted ring must have 15 members")
        ring_ids = {m["person_id"] for m in gt}

        # Check shared IMEIs, multi-SIM rotation, and late-night bursts in CDR
        imei_owners: dict[str, set[str]] = defaultdict(set)
        person_sims: dict[str, set[str]] = defaultdict(set)
        ring_late_calls = 0
        with (DATA_DIR / "cdr.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                imei_owners[row["imei"]].add(row["caller_id"])
                person_sims[row["caller_id"]].add(row["caller_number"])
                hour = int(row["timestamp"][11:13])
                if row["caller_id"] in ring_ids and (hour >= 23 or hour <= 4):
                    ring_late_calls += 1

        shared_imeis = [im for im, owners in imei_owners.items() if len(owners) > 1]
        self.assertGreaterEqual(len(shared_imeis), 3, "Expected >= 3 shared burner IMEIs")
        self.assertGreaterEqual(len(person_sims["P001"]), 4, "Kingpin P001 should rotate >= 4 SIMs")
        self.assertGreaterEqual(ring_late_calls, 500, "Planted ring should exhibit strong late-night call burst signal")

        # Check sub-50k structuring transfers into ring financiers
        struct_targets: Counter[str] = Counter()
        with (DATA_DIR / "transactions.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                amt = float(row["amount"])
                if 45000.0 <= amt < 50000.0 and row["to_person_id"] in ring_ids:
                    struct_targets[row["to_person_id"]] += 1

        self.assertGreaterEqual(sum(struct_targets.values()), 50, "Expected >= 50 structured sub-50k transfers into ring")


if __name__ == "__main__":
    unittest.main(verbosity=2)
