"""Automated verification tests for NetraGraph criminal ring detection.

Run with pytest or python:
    pytest -s tests/test_detection.py
    python tests/test_detection.py
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from modules.analytics import evaluate_ring_detection, run_full_analytics
from modules.db import ensure_database_ready, get_ground_truth_ring, load_all_datasets
from modules.extraction import build_resolution_index, extract_entities
from modules.graph_builder import build_knowledge_graph, find_shortest_path


def test_planted_ring_detection_precision_recall() -> None:
    """Verify NetraGraph detects >= 80% of the planted 15-member criminal ring."""
    ensure_database_ready()
    datasets = load_all_datasets()
    G, person_graph = build_knowledge_graph(datasets)
    analytics = run_full_analytics(datasets, G, person_graph)
    gt = get_ground_truth_ring()

    metrics = evaluate_ring_detection(analytics["suspect_table"], gt, risk_threshold=30.0)
    print(
        f"\n[NetraGraph Benchmark] Recall: {metrics['recall']}% | "
        f"Precision: {metrics['precision']}% | F1: {metrics['f1']}% | "
        f"Top-15 Recall: {metrics['top_15_recall']}% | "
        f"TP={metrics['true_positives']}/{metrics['total_ring']}, FP={metrics['false_positives']}"
    )
    if metrics["missed"]:
        print("Missed ring members:", metrics["missed"])

    assert metrics["total_ring"] == 15
    assert metrics["recall"] >= 80.0, f"Expected recall >= 80%, got {metrics['recall']}%"
    assert metrics["precision"] >= 60.0, f"Expected precision >= 60%, got {metrics['precision']}%"


def test_entity_extraction_and_alias_resolution() -> None:
    """Verify offline extraction handles Indian formats and resolves aliases like Mohd Irfan."""
    ensure_database_ready()
    datasets = load_all_datasets()
    res_index = build_resolution_index(datasets["persons"])
    sample = (
        "On 14-10-2026 near Chickpet Market Hub, Mohd Irfan (+919845011223) "
        "used white Scorpio KA-01-MN-4482 for seizure and Rs. 48,000 transfer to ACCT9001001009."
    )
    out = extract_entities(sample, persons_df=datasets["persons"], res_index=res_index)
    types = {e["type"] for e in out["entities"]}
    resolved_ids = {e["resolved_id"] for e in out["entities"] if e.get("resolved_id")}

    assert {"PERSON", "PHONE", "VEHICLE", "LOCATION", "BANK_ACCOUNT", "DATE"}.issubset(types)
    assert "P002" in resolved_ids, "Expected 'Mohd Irfan' to resolve to P002 (Mohammed Irfan Khan)"
    assert any(ev["event"] == "seizure" for ev in out["events"])


def test_shortest_path_hidden_connection() -> None:
    """Verify shortest path finder connects ring kingpin to Hyderabad financier."""
    ensure_database_ready()
    datasets = load_all_datasets()
    G, _ = build_knowledge_graph(datasets)
    res = find_shortest_path(G, "Vikramjit Singh Gill", "Farhan Siddiqui")
    assert res["found"] is True
    assert res["hops"] >= 1


if __name__ == "__main__":
    test_planted_ring_detection_precision_recall()
    test_entity_extraction_and_alias_resolution()
    test_shortest_path_hidden_connection()
    print("All NetraGraph verification tests passed!")
