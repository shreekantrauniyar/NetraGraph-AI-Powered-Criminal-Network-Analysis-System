"""AI Analytics, Centrality, Community Detection, Link Prediction & Anomaly Engine.

All detectors are deterministic, explainable, and run 100% offline with zero
external API calls.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Set, Tuple

import networkx as nx
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

try:
    import community as community_louvain  # python-louvain
except Exception:
    community_louvain = None


CODED_SLANG_TERMS = (
    "white consignment", "burner", "48k", "packet", "dock", "shell invoice",
    "chickpet book", "party stock", "new sim", "coastal crate", "clear gate",
)


def _norm_dict(d: Dict[str, float]) -> Dict[str, float]:
    if not d:
        return {}
    vals = list(d.values())
    mn, mx = min(vals), max(vals)
    if mx - mn < 1e-12:
        return {k: 0.0 for k in d}
    return {k: (v - mn) / (mx - mn) for k, v in d.items()}


def compute_centralities(person_graph: nx.Graph) -> pd.DataFrame:
    """Compute degree, betweenness, closeness, PageRank, and eigenvector centrality."""
    nodes = list(person_graph.nodes())
    if not nodes:
        return pd.DataFrame(
            columns=[
                "person_id", "degree", "betweenness", "closeness",
                "pagerank", "eigenvector", "key_actor_score",
            ]
        )

    deg = {n: float(person_graph.degree(n, weight="weight")) for n in nodes}
    # Use inverse-weight distance so high-interaction syndicate channels drive shortest paths
    bet_g = person_graph.copy()
    for u, v, d in bet_g.edges(data=True):
        w = max(float(d.get("weight", 1.0)), 0.1)
        d["inv_weight"] = 1.0 / w
    bet = nx.betweenness_centrality(bet_g, weight="inv_weight", normalized=True)
    clo = nx.closeness_centrality(bet_g, distance="inv_weight")
    try:
        pr = nx.pagerank(person_graph, weight="weight", max_iter=200)
    except Exception:
        pr = dict(deg)
    try:
        eig = nx.eigenvector_centrality(person_graph, weight="weight", max_iter=500, tol=1e-4)
    except Exception:
        eig = dict(deg)

    n_deg = _norm_dict(deg)
    n_bet = _norm_dict(bet)
    n_clo = _norm_dict(clo)
    n_pr = _norm_dict(pr)
    n_eig = _norm_dict(eig)

    rows: List[Dict[str, Any]] = []
    for pid in nodes:
        kas = 100.0 * (
            0.22 * n_deg.get(pid, 0.0)
            + 0.25 * n_bet.get(pid, 0.0)
            + 0.08 * n_clo.get(pid, 0.0)
            + 0.25 * n_pr.get(pid, 0.0)
            + 0.20 * n_eig.get(pid, 0.0)
        )
        rows.append(
            {
                "person_id": pid,
                "degree": round(float(deg.get(pid, 0.0)), 4),
                "betweenness": round(float(bet.get(pid, 0.0)), 4),
                "closeness": round(float(clo.get(pid, 0.0)), 4),
                "pagerank": round(float(pr.get(pid, 0.0)), 5),
                "eigenvector": round(float(eig.get(pid, 0.0)), 4),
                "key_actor_score": round(float(kas), 2),
            }
        )
    return pd.DataFrame(rows)


def detect_communities(person_graph: nx.Graph) -> Dict[str, int]:
    """Run Louvain community detection on the Person-Interaction graph."""
    if person_graph.number_of_nodes() == 0:
        return {}
    if person_graph.number_of_edges() == 0:
        return {n: idx for idx, n in enumerate(person_graph.nodes())}
    if community_louvain is not None:
        return community_louvain.best_partition(person_graph, weight="weight", random_state=42)
    comms = nx.algorithms.community.greedy_modularity_communities(person_graph, weight="weight")
    mapping: Dict[str, int] = {}
    for cid, grp in enumerate(comms):
        for node in grp:
            mapping[node] = cid
    return mapping


def predict_hidden_links(
    person_graph: nx.Graph,
    risk_map: Dict[str, float],
    top_n: int = 20,
) -> pd.DataFrame:
    """Suggest probable missing links via Adamic-Adar & Jaccard similarity."""
    if person_graph.number_of_nodes() < 3:
        return pd.DataFrame(columns=["person_a", "name_a", "person_b", "name_b", "adamic_adar", "jaccard", "common_neighbors", "combined_score"])

    # Focus candidate pool on active / elevated-risk actors so computation is sub-second
    active_nodes = [
        n for n in person_graph.nodes()
        if person_graph.degree(n) >= 2 and risk_map.get(n, 0.0) >= 20.0
    ]
    if len(active_nodes) < 4:
        active_nodes = sorted(person_graph.nodes(), key=lambda n: person_graph.degree(n), reverse=True)[:40]

    cand_pairs = []
    active_set = sorted(set(active_nodes))
    for i in range(len(active_set)):
        for j in range(i + 1, len(active_set)):
            u, v = active_set[i], active_set[j]
            if not person_graph.has_edge(u, v):
                cand_pairs.append((u, v))

    if not cand_pairs:
        return pd.DataFrame(columns=["person_a", "name_a", "person_b", "name_b", "adamic_adar", "jaccard", "common_neighbors", "combined_score"])

    aa_map = {(u, v): s for u, v, s in nx.adamic_adar_index(person_graph, cand_pairs)}
    jc_map = {(u, v): s for u, v, s in nx.jaccard_coefficient(person_graph, cand_pairs)}

    rows = []
    for u, v in cand_pairs:
        aa = float(aa_map.get((u, v), 0.0))
        jc = float(jc_map.get((u, v), 0.0))
        common = len(list(nx.common_neighbors(person_graph, u, v)))
        if aa <= 0 and jc <= 0:
            continue
        combined = round(aa * 0.65 + jc * 5.0 * 0.35, 3)
        rows.append(
            {
                "person_a": u,
                "name_a": str(person_graph.nodes[u].get("label", u)),
                "person_b": v,
                "name_b": str(person_graph.nodes[v].get("label", v)),
                "adamic_adar": round(aa, 3),
                "jaccard": round(jc, 3),
                "common_neighbors": common,
                "combined_score": combined,
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    return df.sort_values("combined_score", ascending=False).head(top_n).reset_index(drop=True)


# ---------------------------------------------------------------------------
# Anomaly & Suspicious Pattern Detectors
# ---------------------------------------------------------------------------

def detect_burner_phones(cdr_df: pd.DataFrame, persons_df: pd.DataFrame) -> Dict[str, Any]:
    """(a) Detect multi-SIM IMEIs, rapid SIM rotation, and cross-person shared IMEIs."""
    name_map = dict(zip(persons_df["person_id"], persons_df["name"])) if not persons_df.empty else {}
    if cdr_df.empty:
        return {
            "imei_table": pd.DataFrame(columns=["imei", "unique_sims", "unique_persons", "owners", "call_count", "reason"]),
            "person_sim_table": pd.DataFrame(columns=["person_id", "name", "unique_sims", "unique_imeis", "total_calls"]),
            "flagged_persons": set(),
            "shared_imeis_by_person": defaultdict(set),
        }

    imei_grp = (
        cdr_df.groupby("imei")
        .agg(
            unique_sims=("caller_number", "nunique"),
            unique_persons=("caller_id", "nunique"),
            person_ids=("caller_id", lambda s: sorted(set(s))),
            call_count=("call_id", "count"),
        )
        .reset_index()
    )
    flagged_imei = imei_grp[(imei_grp["unique_sims"] >= 2) | (imei_grp["unique_persons"] >= 2)].copy()
    flagged_imei["owners"] = flagged_imei["person_ids"].apply(lambda ids: ", ".join(f"{i} ({name_map.get(i, i)})" for i in ids))
    flagged_imei["reason"] = flagged_imei.apply(
        lambda r: (
            "Shared burner IMEI across multiple suspects"
            if r["unique_persons"] >= 2
            else f"IMEI rotated {r['unique_sims']} SIM cards"
        ),
        axis=1,
    )
    flagged_imei = flagged_imei.sort_values(["unique_persons", "unique_sims"], ascending=False)

    p_grp = (
        cdr_df.groupby("caller_id")
        .agg(
            unique_sims=("caller_number", "nunique"),
            unique_imeis=("imei", "nunique"),
            total_calls=("call_id", "count"),
        )
        .reset_index()
        .rename(columns={"caller_id": "person_id"})
    )
    p_grp["name"] = p_grp["person_id"].map(lambda x: name_map.get(x, x))
    flagged_p = p_grp[(p_grp["unique_sims"] >= 2) | (p_grp["unique_imeis"] >= 2)].sort_values("unique_sims", ascending=False)

    shared_imeis_by_person: Dict[str, Set[str]] = defaultdict(set)
    for _, row in flagged_imei[flagged_imei["unique_persons"] >= 2].iterrows():
        for pid in row["person_ids"]:
            shared_imeis_by_person[pid].add(str(row["imei"]))

    flagged_persons = set(flagged_p["person_id"]).union(*flagged_imei["person_ids"].tolist()) if not flagged_imei.empty else set(flagged_p["person_id"])

    return {
        "imei_table": flagged_imei[["imei", "unique_sims", "unique_persons", "owners", "call_count", "reason"]],
        "person_sim_table": flagged_p[["person_id", "name", "unique_sims", "unique_imeis", "total_calls"]],
        "flagged_persons": flagged_persons,
        "shared_imeis_by_person": shared_imeis_by_person,
    }


def detect_late_night_bursts(cdr_df: pd.DataFrame, persons_df: pd.DataFrame) -> pd.DataFrame:
    """(b) Detect unusual call bursts between 23:00 and 04:59 IST."""
    cols = ["person_id", "name", "late_calls", "total_calls", "late_ratio", "avg_duration"]
    if cdr_df.empty:
        return pd.DataFrame(columns=cols)
    name_map = dict(zip(persons_df["person_id"], persons_df["name"])) if not persons_df.empty else {}
    df = cdr_df.copy()
    df["hour"] = pd.to_numeric(df["timestamp"].astype(str).str.slice(11, 13), errors="coerce").fillna(12).astype(int)
    df["is_late"] = df["hour"].isin([23, 0, 1, 2, 3, 4])

    agg = (
        df.groupby("caller_id")
        .agg(
            total_calls=("call_id", "count"),
            late_calls=("is_late", "sum"),
            avg_duration=("duration_sec", "mean"),
        )
        .reset_index()
        .rename(columns={"caller_id": "person_id"})
    )
    agg["late_ratio"] = (agg["late_calls"] / agg["total_calls"].clip(lower=1)).round(3)
    agg["name"] = agg["person_id"].map(lambda x: name_map.get(x, x))
    agg["avg_duration"] = agg["avg_duration"].round(1)
    flagged = agg[(agg["late_calls"] >= 8) & (agg["late_ratio"] >= 0.25)].sort_values("late_calls", ascending=False)
    return flagged[cols]


def detect_structuring(txns_df: pd.DataFrame, persons_df: pd.DataFrame) -> pd.DataFrame:
    """(c) Detect smurfing / structuring transfers just below Rs. 50,000 reporting threshold."""
    cols = ["person_id", "name", "structured_txns", "unique_senders", "active_days", "total_amount"]
    if txns_df.empty:
        return pd.DataFrame(columns=cols)
    name_map = dict(zip(persons_df["person_id"], persons_df["name"])) if not persons_df.empty else {}
    sub = txns_df[(txns_df["amount"] >= 45000) & (txns_df["amount"] < 50000)].copy()
    if sub.empty:
        return pd.DataFrame(columns=cols)

    sub["date"] = sub["timestamp"].astype(str).str.slice(0, 10)
    grp = (
        sub.groupby("to_person_id")
        .agg(
            structured_txns=("txn_id", "count"),
            unique_senders=("from_person_id", "nunique"),
            total_amount=("amount", "sum"),
            active_days=("date", "nunique"),
        )
        .reset_index()
        .rename(columns={"to_person_id": "person_id"})
    )
    grp["name"] = grp["person_id"].map(lambda x: name_map.get(x, x))
    grp["total_amount"] = grp["total_amount"].round(2)
    flagged = grp[grp["structured_txns"] >= 3].sort_values("structured_txns", ascending=False)
    return flagged[cols]


def detect_circular_flows(txns_df: pd.DataFrame, persons_df: pd.DataFrame) -> Dict[str, Any]:
    """(d) Detect round-tripping / circular money-laundering cycles."""
    if txns_df.empty:
        return {"cycles_table": pd.DataFrame(), "cycle_counts": defaultdict(int)}
    name_map = dict(zip(persons_df["person_id"], persons_df["name"])) if not persons_df.empty else {}
    sig = txns_df[txns_df["amount"] >= 20000]
    dg = nx.DiGraph()
    for _, row in sig.iterrows():
        u_raw, v_raw = row.get("from_person_id"), row.get("to_person_id")
        if pd.isna(u_raw) or pd.isna(v_raw):
            continue
        u, v = str(u_raw).strip(), str(v_raw).strip()
        amt = float(row["amount"]) if pd.notna(row.get("amount")) else 0.0
        if not u or not v or u == v:
            continue
        if dg.has_edge(u, v):
            dg[u][v]["amount"] += amt
            dg[u][v]["count"] += 1
        else:
            dg.add_edge(u, v, amount=amt, count=1)

    # Restrict to SCCs with size >= 2 for fast exact simple_cycles
    cycles_rows: List[Dict[str, Any]] = []
    cycle_counts: Dict[str, int] = defaultdict(int)
    seen_sets = set()
    for scc in nx.strongly_connected_components(dg):
        if len(scc) < 2:
            continue
        sub = dg.subgraph(scc)
        try:
            cycle_iter = nx.simple_cycles(sub, length_bound=5)
        except TypeError:
            cycle_iter = nx.simple_cycles(sub)
        for cyc in cycle_iter:
            if 2 <= len(cyc) <= 5:
                key = frozenset(cyc)
                if key in seen_sets and len(cyc) > 2:
                    continue
                seen_sets.add(key)
                edge_amts = [sub[cyc[i]][cyc[(i + 1) % len(cyc)]]["amount"] for i in range(len(cyc))]
                for pid in cyc:
                    cycle_counts[pid] += 1
                path_names = " → ".join(f"{p} ({name_map.get(p, p)})" for p in cyc + [cyc[0]])
                cycles_rows.append(
                    {
                        "cycle_length": len(cyc),
                        "participants": ", ".join(cyc),
                        "cycle_path": path_names,
                        "min_leg_amount": round(min(edge_amts), 2),
                        "total_cycle_volume": round(sum(edge_amts), 2),
                    }
                )
            if len(cycles_rows) >= 25:
                break

    df = pd.DataFrame(cycles_rows)
    if not df.empty:
        df = df.sort_values("total_cycle_volume", ascending=False).reset_index(drop=True)
    return {"cycles_table": df, "cycle_counts": cycle_counts}


def detect_rapid_passthrough(txns_df: pd.DataFrame, persons_df: pd.DataFrame) -> pd.DataFrame:
    """(e) Detect accounts receiving and forwarding >= 75% of funds within 4 hours."""
    if txns_df.empty:
        return pd.DataFrame()
    name_map = dict(zip(persons_df["person_id"], persons_df["name"])) if not persons_df.empty else {}
    df = txns_df.copy()
    df["dt"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["dt"])

    in_by_p = df.groupby("to_person_id")
    out_by_p = df.groupby("from_person_id")

    rows: List[Dict[str, Any]] = []
    common_pids = set(in_by_p.groups.keys()).intersection(set(out_by_p.groups.keys()))
    for pid in common_pids:
        ins = in_by_p.get_group(pid)
        outs = out_by_p.get_group(pid)
        total_in = float(ins["amount"].sum())
        total_out = float(outs["amount"].sum())
        if total_in < 100000:
            continue
        rapid_hits = 0
        for _, in_row in ins.iterrows():
            in_t = in_row["dt"]
            in_amt = float(in_row["amount"])
            if in_amt < 25000:
                continue
            window_outs = outs[(outs["dt"] >= in_t) & (outs["dt"] <= in_t + pd.Timedelta(hours=4))]
            if not window_outs.empty and float(window_outs["amount"].sum()) >= 0.75 * in_amt:
                rapid_hits += 1
        ratio = round(min(total_out / max(total_in, 1.0), 1.5), 3)
        if rapid_hits >= 3 and ratio >= 0.70:
            rows.append(
                {
                    "person_id": pid,
                    "name": name_map.get(pid, pid),
                    "rapid_passthrough_events": rapid_hits,
                    "total_inflow": round(total_in, 2),
                    "total_outflow": round(total_out, 2),
                    "out_to_in_ratio": ratio,
                }
            )
    res = pd.DataFrame(rows)
    if not res.empty:
        res = res.sort_values("rapid_passthrough_events", ascending=False).reset_index(drop=True)
    return res


def detect_repeat_offenders(
    datasets: Dict[str, pd.DataFrame],
    G: nx.MultiDiGraph,
) -> pd.DataFrame:
    """(f) Detect multi-case repeat offenders across prior history & current FIRs."""
    persons_df = datasets.get("persons", pd.DataFrame())
    history_df = datasets.get("criminal_history", pd.DataFrame())
    if persons_df.empty:
        return pd.DataFrame()

    hist_counts = history_df.groupby("person_id")["case_number"].nunique().to_dict() if not history_df.empty else {}
    hist_statuses = (
        history_df.groupby("person_id")["status"].apply(lambda s: ", ".join(sorted(set(str(x) for x in s if pd.notna(x))))).to_dict()
        if not history_df.empty
        else {}
    )
    hist_sections = (
        history_df.groupby("person_id")["ipc_bns_section"].apply(lambda s: "; ".join(sorted(set(str(x) for x in s if pd.notna(x))))).to_dict()
        if not history_df.empty
        else {}
    )

    rows: List[Dict[str, Any]] = []
    for _, row in persons_df.iterrows():
        pid = str(row["person_id"])
        fir_cases = 0
        if G.has_node(pid):
            for nb in G.neighbors(pid):
                if G.nodes[nb].get("node_type") == "Case" and str(G.nodes[nb].get("fir_id", "")).startswith("FIR"):
                    fir_cases += 1
        prior_cases = int(hist_counts.get(pid, 0))
        total_cases = fir_cases + prior_cases
        if total_cases >= 2:
            rows.append(
                {
                    "person_id": pid,
                    "name": str(row["name"]),
                    "current_fir_mentions": fir_cases,
                    "prior_cases": prior_cases,
                    "total_cases": total_cases,
                    "statuses": hist_statuses.get(pid, "Suspect in Active FIRs"),
                    "sections": hist_sections.get(pid, "Active Investigation"),
                }
            )
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("total_cases", ascending=False).reset_index(drop=True)
    return df


def run_full_analytics(
    datasets: Dict[str, pd.DataFrame],
    G: nx.MultiDiGraph,
    person_graph: nx.Graph,
) -> Dict[str, Any]:
    """Run all centrality, community, anomaly, Isolation Forest, and explainable risk scoring."""
    persons_df = datasets.get("persons", pd.DataFrame())
    cdr_df = datasets.get("cdr", pd.DataFrame())
    txns_df = datasets.get("transactions", pd.DataFrame())
    social_df = datasets.get("social_media", pd.DataFrame())

    # 1. Centrality & Louvain
    if persons_df.empty:
        empty_suspect = pd.DataFrame(
            columns=[
                "person_id", "name", "aliases", "city", "area", "occupation", "community_id",
                "degree_count", "weighted_degree", "degree", "betweenness", "closeness",
                "pagerank", "eigenvector", "key_actor_score", "unique_sims", "shared_imei_count",
                "late_night_calls", "late_ratio", "structured_rx", "structured_tx",
                "cycle_count", "passthrough_events", "fir_mentions", "prior_cases",
                "coded_posts", "total_txn_volume", "inflow", "outflow",
                "iso_anomaly_score", "iso_flagged", "risk_score", "priority",
                "predicted_role", "role_explanation", "investigation_lead",
                "pts_network", "pts_telecom", "pts_financial", "pts_fir_history",
                "pts_isolation_forest", "pts_social",
            ]
        )
        return {
            "suspect_table": empty_suspect,
            "risk_map": {},
            "communities": {},
            "community_summary": pd.DataFrame(columns=["community_id", "members", "avg_risk", "max_risk", "high_risk_count", "top_actor"]),
            "link_predictions": pd.DataFrame(columns=["person_a", "name_a", "person_b", "name_b", "adamic_adar", "jaccard", "common_neighbors", "combined_score"]),
            "burner_phones": detect_burner_phones(cdr_df, persons_df),
            "late_night": detect_late_night_bursts(cdr_df, persons_df),
            "structuring": detect_structuring(txns_df, persons_df),
            "circular_flows": pd.DataFrame(columns=["cycle_length", "participants", "cycle_path", "min_leg_amount", "total_cycle_volume"]),
            "passthrough": pd.DataFrame(columns=["person_id", "name", "rapid_passthrough_events", "total_inflow", "total_outflow", "out_to_in_ratio"]),
            "repeat_offenders": pd.DataFrame(columns=["person_id", "name", "current_fir_mentions", "prior_cases", "total_cases", "statuses", "sections"]),
            "alerts": [],
        }

    cent_df = compute_centralities(person_graph)
    comm_map = detect_communities(person_graph)

    # 2. All 6 Rule-based / Graph Anomaly Detectors
    burner_res = detect_burner_phones(cdr_df, persons_df)
    late_df = detect_late_night_bursts(cdr_df, persons_df)
    struct_df = detect_structuring(txns_df, persons_df)
    cycle_res = detect_circular_flows(txns_df, persons_df)
    passthrough_df = detect_rapid_passthrough(txns_df, persons_df)
    repeat_df = detect_repeat_offenders(datasets, G)

    # Lookup dictionaries
    sim_count_map = dict(zip(burner_res["person_sim_table"]["person_id"], burner_res["person_sim_table"]["unique_sims"])) if not burner_res["person_sim_table"].empty else {}
    shared_imei_map = burner_res["shared_imeis_by_person"]
    late_map = dict(zip(late_df["person_id"], late_df["late_calls"])) if not late_df.empty else {}
    late_ratio_map = dict(zip(late_df["person_id"], late_df["late_ratio"])) if not late_df.empty else {}
    struct_map = dict(zip(struct_df["person_id"], struct_df["structured_txns"])) if not struct_df.empty else {}
    struct_amt_map = dict(zip(struct_df["person_id"], struct_df["total_amount"])) if not struct_df.empty else {}
    cycle_counts = cycle_res["cycle_counts"]
    passthrough_map = dict(zip(passthrough_df["person_id"], passthrough_df["rapid_passthrough_events"])) if not passthrough_df.empty else {}
    fir_map = dict(zip(repeat_df["person_id"], repeat_df["current_fir_mentions"])) if not repeat_df.empty else {}
    prior_map = dict(zip(repeat_df["person_id"], repeat_df["prior_cases"])) if not repeat_df.empty else {}

    # Also capture single-FIR / single-prior mentions
    if not repeat_df.empty:
        pass
    history_df = datasets.get("criminal_history", pd.DataFrame())
    if not history_df.empty:
        for pid, cnt in history_df.groupby("person_id")["case_number"].nunique().items():
            prior_map.setdefault(pid, int(cnt))
    for pid in person_graph.nodes():
        if pid not in fir_map and G.has_node(pid):
            fir_cnt = sum(
                1 for nb in G.neighbors(pid)
                if G.nodes[nb].get("node_type") == "Case" and str(G.nodes[nb].get("fir_id", "")).startswith("FIR")
            )
            fir_map[pid] = fir_cnt

    # Financial inflows/outflows per person
    inflow_map = txns_df.groupby("to_person_id")["amount"].sum().to_dict() if not txns_df.empty else {}
    outflow_map = txns_df.groupby("from_person_id")["amount"].sum().to_dict() if not txns_df.empty else {}

    # Coded social media posts per person
    coded_posts_map: Dict[str, int] = defaultdict(int)
    if not social_df.empty:
        for _, r in social_df.iterrows():
            txt = str(r.get("content") or "").lower()
            if any(term in txt for term in CODED_SLANG_TERMS):
                coded_posts_map[str(r.get("person_id") or "")] += 1

    # Structuring senders also participate in smurfing
    struct_sender_map: Dict[str, int] = defaultdict(int)
    if not txns_df.empty:
        sub_s = txns_df[(txns_df["amount"] >= 45000) & (txns_df["amount"] < 50000)]
        for pid, cnt in sub_s.groupby("from_person_id")["txn_id"].count().items():
            struct_sender_map[str(pid)] = int(cnt)

    # 3. Feature Matrix for Isolation Forest (Detector g)
    cent_lookup = cent_df.set_index("person_id").to_dict(orient="index") if not cent_df.empty else {}
    feat_rows: List[Dict[str, Any]] = []
    for _, row in persons_df.iterrows():
        pid = str(row["person_id"])
        c_info = cent_lookup.get(pid, {})
        w_deg = float(person_graph.degree(pid, weight="weight")) if person_graph.has_node(pid) else 0.0
        n_deg = int(person_graph.degree(pid)) if person_graph.has_node(pid) else 0
        sims = int(sim_count_map.get(pid, 1))
        shared_imei_cnt = len(shared_imei_map.get(pid, set()))
        late_cnt = int(late_map.get(pid, 0))
        struct_rx = int(struct_map.get(pid, 0))
        struct_tx = int(struct_sender_map.get(pid, 0))
        cyc_cnt = int(cycle_counts.get(pid, 0))
        pass_cnt = int(passthrough_map.get(pid, 0))
        fir_cnt = int(fir_map.get(pid, 0))
        prior_cnt = int(prior_map.get(pid, 0))
        coded_cnt = int(coded_posts_map.get(pid, 0))
        tot_vol = float(inflow_map.get(pid, 0.0)) + float(outflow_map.get(pid, 0.0))

        feat_rows.append(
            {
                "person_id": pid,
                "name": "" if pd.isna(row.get("name")) else str(row["name"]),
                "aliases": "" if pd.isna(row.get("aliases")) else str(row["aliases"]),
                "city": "" if pd.isna(row.get("city")) else str(row["city"]),
                "area": "" if pd.isna(row.get("area")) else str(row["area"]),
                "occupation": "" if pd.isna(row.get("occupation")) else str(row["occupation"]),
                "community_id": int(comm_map.get(pid, -1)),
                "degree_count": n_deg,
                "weighted_degree": round(w_deg, 2),
                "degree": float(c_info.get("degree", 0.0)),
                "betweenness": float(c_info.get("betweenness", 0.0)),
                "closeness": float(c_info.get("closeness", 0.0)),
                "pagerank": float(c_info.get("pagerank", 0.0)),
                "eigenvector": float(c_info.get("eigenvector", 0.0)),
                "key_actor_score": float(c_info.get("key_actor_score", 0.0)),
                "unique_sims": sims,
                "shared_imei_count": shared_imei_cnt,
                "late_night_calls": late_cnt,
                "late_ratio": float(late_ratio_map.get(pid, 0.0)),
                "structured_rx": struct_rx,
                "structured_tx": struct_tx,
                "cycle_count": cyc_cnt,
                "passthrough_events": pass_cnt,
                "fir_mentions": fir_cnt,
                "prior_cases": prior_cnt,
                "coded_posts": coded_cnt,
                "total_txn_volume": round(tot_vol, 2),
                "inflow": round(float(inflow_map.get(pid, 0.0)), 2),
                "outflow": round(float(outflow_map.get(pid, 0.0)), 2),
            }
        )

    feat_df = pd.DataFrame(feat_rows)
    iso_cols = [
        "weighted_degree", "betweenness", "unique_sims", "shared_imei_count",
        "late_night_calls", "structured_rx", "structured_tx", "cycle_count",
        "passthrough_events", "fir_mentions", "prior_cases", "coded_posts",
    ]
    if len(feat_df) >= 10:
        X = feat_df[iso_cols].fillna(0.0).to_numpy(dtype=float)
        Xs = StandardScaler().fit_transform(X)
        iso = IsolationForest(contamination=0.07, random_state=42)
        preds = iso.fit_predict(Xs)
        raw_scores = -iso.score_samples(Xs)  # higher = more anomalous
        mn, mx = float(raw_scores.min()), float(raw_scores.max())
        norm_iso = ((raw_scores - mn) / max(mx - mn, 1e-9)) * 100.0
        feat_df["iso_anomaly_score"] = np.round(norm_iso, 2)
        feat_df["iso_flagged"] = preds == -1
    else:
        feat_df["iso_anomaly_score"] = 0.0
        feat_df["iso_flagged"] = False

    # 4. Explainable Composite Risk Score (0-100) + Role Classification + Lead Summary
    risk_scores: List[float] = []
    priorities: List[str] = []
    roles: List[str] = []
    role_reasons: List[str] = []
    leads: List[str] = []
    p_net, p_tel, p_fin, p_fir, p_iso, p_soc = [], [], [], [], [], []

    for _, r in feat_df.iterrows():
        pid = r["person_id"]
        # 6 transparent pillars totaling 0..100
        pts_net = min(20.0, r["key_actor_score"] * 0.25)
        pts_tel = min(
            20.0,
            max(0, r["unique_sims"] - 1) * 3.0
            + r["shared_imei_count"] * 7.0
            + min(6.0, r["late_night_calls"] * 0.15),
        )
        net_retained = max(0.0, float(r["inflow"]) - float(r["outflow"]))
        sink_consolidation = (
            min(16.0, net_retained / 200000.0)
            if r["inflow"] >= 1000000 and r["inflow"] > r["outflow"] * 1.5
            else 0.0
        )
        pts_fin = min(
            25.0,
            min(10.0, (r["structured_rx"] + r["structured_tx"]) * 2.0)
            + min(8.0, r["cycle_count"] * 4.5)
            + min(7.0, r["passthrough_events"] * 2.5)
            + sink_consolidation,
        )
        pts_fir = min(20.0, r["fir_mentions"] * 2.5 + r["prior_cases"] * 3.0)
        pts_iso = min(10.0, r["iso_anomaly_score"] * 0.10)
        pts_soc = min(5.0, r["coded_posts"] * 1.8)

        total_risk = round(min(100.0, pts_net + pts_tel + pts_fin + pts_fir + pts_iso + pts_soc), 1)
        risk_scores.append(total_risk)
        p_net.append(round(pts_net, 1))
        p_tel.append(round(pts_tel, 1))
        p_fin.append(round(pts_fin, 1))
        p_fir.append(round(pts_fir, 1))
        p_iso.append(round(pts_iso, 1))
        p_soc.append(round(pts_soc, 1))

        if total_risk >= 70.0:
            priorities.append("Critical")
        elif total_risk >= 50.0:
            priorities.append("High")
        elif total_risk >= 30.0:
            priorities.append("Medium")
        else:
            priorities.append("Low")

        # Role inference purely from graph + behavioral signals (never ground truth)
        neighbor_comms = set()
        if person_graph.has_node(pid):
            neighbor_comms = {comm_map.get(nb, -1) for nb in person_graph.neighbors(pid)}

        if (
            total_risk >= 75
            and r["eigenvector"] >= 0.28
            and r["inflow"] >= 2000000
            and r["inflow"] > r["outflow"] * 1.5
            and r["passthrough_events"] <= 2
        ):
            role = "Kingpin / Central Hub"
            r_why = f"Top PageRank ({r['pagerank']:.4f}) & eigenvector ({r['eigenvector']:.3f}) with Rs. {int(net_retained):,} net inbound consolidation."
        elif total_risk >= 45 and (r["structured_rx"] >= 3 or r["passthrough_events"] >= 5 or r["cycle_count"] >= 2):
            role = "Financier / Hawala Broker"
            r_why = f"Structured/circular flows ({r['structured_rx']} sub-50k rx, {r['cycle_count']} cycles, {r['passthrough_events']} pass-throughs)."
        elif total_risk >= 45 and (r["betweenness"] >= 0.03 or len(neighbor_comms) >= 3):
            role = "Broker-Bridge"
            r_why = f"Bridges {max(1, len(neighbor_comms))} network clusters with betweenness {r['betweenness']:.3f}."
        elif total_risk >= 32 and (r["unique_sims"] >= 2 or r["late_night_calls"] >= 10 or r["fir_mentions"] >= 1):
            role = "Courier / Field Operative"
            r_why = f"Operates {r['unique_sims']} SIMs with {r['late_night_calls']} late-night calls and field FIR mentions."
        elif total_risk >= 22:
            role = "Peripheral Associate"
            r_why = "Secondary contact with elevated co-occurrence or flagged associate ties."
        else:
            role = "Normal Citizen"
            r_why = "Baseline diurnal calling and normal retail transaction profile."

        roles.append(role)
        role_reasons.append(r_why)

        # Auto-generated plain-English Investigation Lead
        lead_clauses: List[str] = []
        if len(neighbor_comms) >= 2:
            lead_clauses.append(f"bridges {len(neighbor_comms)} clusters")
        if r["structured_rx"] > 0 or r["passthrough_events"] > 0:
            amt_str = f"Rs. {int(struct_amt_map.get(pid, r['inflow'])):,}"
            lead_clauses.append(f"received {amt_str} via {r['structured_rx']} structured / {r['passthrough_events']} pass-through transfers")
        elif r["inflow"] >= 400000:
            lead_clauses.append(f"consolidated Rs. {int(r['inflow']):,} in network inflows")
        if r["cycle_count"] > 0:
            lead_clauses.append(f"participates in {r['cycle_count']} circular money-laundering loop(s)")
        if pid in shared_imei_map:
            imei_list = ", ".join(sorted(shared_imei_map[pid]))
            peers = []
            for im in shared_imei_map[pid]:
                row_im = burner_res["imei_table"][burner_res["imei_table"]["imei"] == im]
                if not row_im.empty:
                    peers.append(str(row_im.iloc[0]["owners"]))
            lead_clauses.append(f"shares burner IMEI {imei_list}")
        elif r["unique_sims"] >= 2:
            lead_clauses.append(f"rotates {r['unique_sims']} SIM cards with {r['late_night_calls']} late-night calls")
        if r["fir_mentions"] > 0 or r["prior_cases"] > 0:
            lead_clauses.append(f"appears in {r['fir_mentions']} active FIR(s) and {r['prior_cases']} prior case(s)")

        if lead_clauses:
            leads.append(f"{r['name']} ({pid}) " + ", ".join(lead_clauses) + ".")
        else:
            leads.append(f"{r['name']} ({pid}) shows no significant criminal indicators.")

    feat_df["risk_score"] = risk_scores
    feat_df["priority"] = priorities
    feat_df["predicted_role"] = roles
    feat_df["role_explanation"] = role_reasons
    feat_df["investigation_lead"] = leads
    feat_df["pts_network"] = p_net
    feat_df["pts_telecom"] = p_tel
    feat_df["pts_financial"] = p_fin
    feat_df["pts_fir_history"] = p_fir
    feat_df["pts_isolation_forest"] = p_iso
    feat_df["pts_social"] = p_soc

    feat_df = feat_df.sort_values(["risk_score", "key_actor_score"], ascending=False).reset_index(drop=True)
    risk_map = dict(zip(feat_df["person_id"], feat_df["risk_score"]))

    # 5. Link Prediction
    link_pred_df = predict_hidden_links(person_graph, risk_map=risk_map, top_n=20)

    # 6. Community summary table
    comm_df = (
        feat_df.groupby("community_id")
        .agg(
            members=("person_id", "count"),
            avg_risk=("risk_score", "mean"),
            max_risk=("risk_score", "max"),
            high_risk_count=("priority", lambda s: sum(x in ("Critical", "High") for x in s)),
            top_actor=("name", "first"),
        )
        .reset_index()
        .sort_values(["max_risk", "avg_risk"], ascending=False)
    )
    comm_df["avg_risk"] = comm_df["avg_risk"].round(1)

    # 7. Real-time Alert Feed
    alerts: List[Dict[str, str]] = []
    for _, r in feat_df[feat_df["priority"].isin(["Critical", "High"])].head(12).iterrows():
        alerts.append(
            {
                "severity": r["priority"].upper(),
                "entity": f"{r['name']} ({r['person_id']})",
                "category": r["predicted_role"],
                "message": r["investigation_lead"],
                "score": f"{r['risk_score']:.1f}/100",
            }
        )
    if not cycle_res["cycles_table"].empty:
        top_cyc = cycle_res["cycles_table"].iloc[0]
        alerts.insert(
            1,
            {
                "severity": "CRITICAL",
                "entity": top_cyc["participants"],
                "category": "Circular Hawala Flow",
                "message": f"Detected {top_cyc['cycle_length']}-node money loop ({top_cyc['cycle_path']}) totaling Rs. {top_cyc['total_cycle_volume']:,.0f}.",
                "score": "CYCLE",
            },
        )

    return {
        "suspect_table": feat_df,
        "risk_map": risk_map,
        "communities": comm_map,
        "community_summary": comm_df,
        "link_predictions": link_pred_df,
        "burner_phones": burner_res,
        "late_night": late_df,
        "structuring": struct_df,
        "circular_flows": cycle_res["cycles_table"],
        "passthrough": passthrough_df,
        "repeat_offenders": repeat_df,
        "alerts": alerts,
    }


def evaluate_ring_detection(
    suspect_df: pd.DataFrame,
    ground_truth: List[Dict[str, str]],
    risk_threshold: float = 30.0,
) -> Dict[str, Any]:
    """Benchmark precision, recall, and F1 against the synthetic planted ring."""
    if not ground_truth or suspect_df.empty:
        return {
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "top_15_recall": 0.0,
            "true_positives": 0,
            "false_positives": 0,
            "false_negatives": len(ground_truth),
            "total_ring": len(ground_truth),
            "missed": [],
        }

    gt_ids = {item["person_id"] for item in ground_truth}
    gt_names = {item["person_id"]: f"{item['name']} ({item['role']})" for item in ground_truth}

    # Predicted positives: elevated risk (Critical/High/Medium >= threshold) OR Isolation Forest flagged
    pred_df = suspect_df[(suspect_df["risk_score"] >= risk_threshold) | (suspect_df["iso_flagged"])]
    pred_ids = set(pred_df["person_id"])

    tp = len(gt_ids.intersection(pred_ids))
    fp = len(pred_ids - gt_ids)
    fn = len(gt_ids - pred_ids)

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)

    top_15_ids = set(suspect_df.head(15)["person_id"])
    top_15_recall = len(gt_ids.intersection(top_15_ids)) / max(len(gt_ids), 1)

    return {
        "precision": round(precision * 100.0, 1),
        "recall": round(recall * 100.0, 1),
        "f1": round(f1 * 100.0, 1),
        "top_15_recall": round(top_15_recall * 100.0, 1),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "total_ring": len(gt_ids),
        "missed": [gt_names[m] for m in sorted(gt_ids - pred_ids)],
    }
