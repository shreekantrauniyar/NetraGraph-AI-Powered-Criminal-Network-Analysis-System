"""Unified Knowledge Graph builder & relationship mapping for NetraGraph.

Constructs:
1. ``G`` (``nx.MultiDiGraph``): Full heterogeneous graph with 8 typed node classes
   (Person, Phone, Account, Vehicle, Location, Organization, Event, Case) and
   typed weighted edges (CALLED, TRANSFERRED_TO, MENTIONED_IN, OWNS, SEEN_AT,
   ASSOCIATED_WITH, CO_ACCUSED).
2. ``person_graph`` (``nx.Graph``): Resolved Person-to-Person weighted interaction
   projection for centrality, Louvain clustering, and link prediction.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, List, Optional, Set, Tuple

import networkx as nx
import pandas as pd

from modules.extraction import build_resolution_index, extract_entities

NODE_COLORS: Dict[str, str] = {
    "Person": "#00D4FF",
    "Phone": "#F59E0B",
    "Account": "#3B82F6",
    "Vehicle": "#EC4899",
    "Location": "#10B981",
    "Organization": "#A855F7",
    "Event": "#EF4444",
    "Case": "#F97316",
}


def _s(val: Any) -> str:
    return "" if val is None or pd.isna(val) else str(val).strip()


def _i(val: Any, default: int = 0) -> int:
    try:
        return default if val is None or pd.isna(val) else int(float(val))
    except (ValueError, TypeError):
        return default


def _f(val: Any, default: float = 0.0) -> float:
    try:
        return default if val is None or pd.isna(val) else float(val)
    except (ValueError, TypeError):
        return default


def _add_node(G: nx.MultiDiGraph, node_id: str, node_type: str, label: str, **attrs: Any) -> None:
    if not G.has_node(node_id):
        G.add_node(node_id, node_type=node_type, label=label, **attrs)
    else:
        for k, v in attrs.items():
            if v is not None and (k not in G.nodes[node_id] or not G.nodes[node_id][k]):
                G.nodes[node_id][k] = v


def _add_weighted_edge(
    G: nx.MultiDiGraph,
    src: str,
    dst: str,
    rel_type: str,
    weight: float = 1.0,
    timestamp: str = "",
    **attrs: Any,
) -> None:
    """Aggregate parallel edges of the same rel_type to keep the graph crisp & fast."""
    if G.has_edge(src, dst):
        for key, data in G[src][dst].items():
            if data.get("rel_type") == rel_type:
                data["weight"] = float(data.get("weight", 1.0)) + float(weight)
                data["count"] = int(data.get("count", 1)) + 1
                if timestamp and (not data.get("last_seen") or timestamp > data["last_seen"]):
                    data["last_seen"] = timestamp
                if timestamp and (not data.get("first_seen") or timestamp < data["first_seen"]):
                    data["first_seen"] = timestamp
                for k, v in attrs.items():
                    if isinstance(v, (int, float)) and k in data:
                        data[k] = data[k] + v
                return
    G.add_edge(
        src,
        dst,
        rel_type=rel_type,
        weight=float(weight),
        count=1,
        first_seen=timestamp,
        last_seen=timestamp,
        **attrs,
    )


def build_knowledge_graph(
    datasets: Dict[str, pd.DataFrame],
    date_range: Optional[Tuple[str, str]] = None,
    ingested_df: Optional[pd.DataFrame] = None,
) -> Tuple[nx.MultiDiGraph, nx.Graph]:
    """Build unified heterogeneous MultiDiGraph and Person-interaction Graph."""
    G = nx.MultiDiGraph()
    persons_df = datasets.get("persons", pd.DataFrame())
    cdr_df = datasets.get("cdr", pd.DataFrame())
    txns_df = datasets.get("transactions", pd.DataFrame())
    firs_df = datasets.get("fir_reports", pd.DataFrame())
    social_df = datasets.get("social_media", pd.DataFrame())
    history_df = datasets.get("criminal_history", pd.DataFrame())

    # Optional temporal slicing
    if date_range and date_range[0] and date_range[1]:
        start_d, end_d = date_range[0], date_range[1] + " 23:59:59"
        if not cdr_df.empty:
            cdr_df = cdr_df[(cdr_df["timestamp"] >= start_d) & (cdr_df["timestamp"] <= end_d)]
        if not txns_df.empty:
            txns_df = txns_df[(txns_df["timestamp"] >= start_d) & (txns_df["timestamp"] <= end_d)]
        if not firs_df.empty:
            firs_df = firs_df[(firs_df["date"] >= date_range[0]) & (firs_df["date"] <= date_range[1])]
        if not social_df.empty:
            social_df = social_df[(social_df["timestamp"] >= start_d) & (social_df["timestamp"] <= end_d)]

    # Track person-to-person aggregated evidence
    p_links: Dict[Tuple[str, str], Dict[str, Any]] = defaultdict(
        lambda: {
            "weight": 0.0,
            "call_count": 0,
            "late_night_calls": 0,
            "txn_count": 0,
            "txn_amount": 0.0,
            "shared_imeis": set(),
            "fir_co_mentions": 0,
            "social_mentions": 0,
            "co_accused_cases": 0,
            "channels": set(),
        }
    )

    def add_p_link(u: str, v: str, w: float, channel: str, **updates: Any) -> None:
        if not u or not v or u == v:
            return
        a, b = (u, v) if u < v else (v, u)
        entry = p_links[(a, b)]
        entry["weight"] += w
        entry["channels"].add(channel)
        for k, val in updates.items():
            if k == "shared_imei":
                entry["shared_imeis"].add(val)
            else:
                entry[k] = entry.get(k, 0) + val

    # 1. Persons & owned assets
    phone_to_person: Dict[str, str] = {}
    handle_to_person: Dict[str, str] = {}
    imei_to_persons: Dict[str, Set[str]] = defaultdict(set)

    if not persons_df.empty:
        for _, row in persons_df.iterrows():
            pid = _s(row.get("person_id"))
            if not pid:
                continue
            _add_node(
                G,
                pid,
                "Person",
                _s(row.get("name")) or pid,
                aliases=_s(row.get("aliases")),
                age=_i(row.get("age"), 0),
                area=_s(row.get("area")),
                city=_s(row.get("city")),
                occupation=_s(row.get("occupation")),
            )
            ph = _s(row.get("primary_phone"))
            if ph:
                ph_id = f"PH:{ph}"
                phone_to_person[ph] = pid
                _add_node(G, ph_id, "Phone", ph)
                _add_weighted_edge(G, pid, ph_id, "OWNS", weight=1.0)
            acct = _s(row.get("primary_account"))
            if acct:
                ac_id = f"ACCT:{acct}"
                _add_node(G, ac_id, "Account", acct, upi=_s(row.get("upi_id")))
                _add_weighted_edge(G, pid, ac_id, "OWNS", weight=1.0)
            veh = _s(row.get("vehicle_plate"))
            if veh:
                vh_id = f"VEH:{veh}"
                _add_node(G, vh_id, "Vehicle", veh)
                _add_weighted_edge(G, pid, vh_id, "OWNS", weight=1.0)
            city = _s(row.get("city"))
            area = _s(row.get("area"))
            if area:
                loc_id = f"LOC:{area}"
                _add_node(G, loc_id, "Location", area, city=city)
                _add_weighted_edge(G, pid, loc_id, "SEEN_AT", weight=0.5)

    # 2. CDR (Phones, Towers, Calls, Shared Burner IMEIs)
    if not cdr_df.empty:
        for _, row in cdr_df.iterrows():
            c_id = _s(row.get("caller_id"))
            r_id = _s(row.get("receiver_id"))
            c_num = _s(row.get("caller_number"))
            r_num = _s(row.get("receiver_number"))
            if not c_num or not r_num:
                continue
            ts = _s(row.get("timestamp"))
            imei = _s(row.get("imei"))
            tower = _s(row.get("tower_location")) or "Unknown Tower"
            city = _s(row.get("tower_city"))

            c_ph = f"PH:{c_num}"
            r_ph = f"PH:{r_num}"
            _add_node(G, c_ph, "Phone", c_num)
            _add_node(G, r_ph, "Phone", r_num)
            if c_id and G.has_node(c_id):
                _add_weighted_edge(G, c_id, c_ph, "OWNS", weight=0.6, timestamp=ts)
                phone_to_person[c_num] = c_id
                if imei:
                    imei_to_persons[imei].add(c_id)
            if r_id and G.has_node(r_id):
                _add_weighted_edge(G, r_id, r_ph, "OWNS", weight=0.6, timestamp=ts)
                phone_to_person[r_num] = r_id

            _add_weighted_edge(G, c_ph, r_ph, "CALLED", weight=1.0, timestamp=ts, duration_sec=_i(row.get("duration_sec"), 0))
            loc_id = f"LOC:{tower}"
            _add_node(G, loc_id, "Location", tower, city=city, lat=_f(row.get("tower_lat"), 0.0), lon=_f(row.get("tower_lon"), 0.0))
            if c_id and G.has_node(c_id):
                _add_weighted_edge(G, c_id, loc_id, "SEEN_AT", weight=0.3, timestamp=ts)

            try:
                hour = int(ts[11:13]) if len(ts) >= 13 else 12
            except ValueError:
                hour = 12
            is_late = 1 if (hour >= 23 or hour <= 4) else 0
            add_p_link(c_id, r_id, 0.8 + (0.7 * is_late), "CDR", call_count=1, late_night_calls=is_late)

        # Shared IMEI links (strong criminal indicator)
        for imei, owners in imei_to_persons.items():
            if len(owners) > 1:
                owner_list = sorted(owners)
                for i in range(len(owner_list)):
                    for j in range(i + 1, len(owner_list)):
                        u, v = owner_list[i], owner_list[j]
                        _add_weighted_edge(G, u, v, "ASSOCIATED_WITH", weight=5.0, reason=f"Shared IMEI {imei}")
                        add_p_link(u, v, 5.0, "SHARED_IMEI", shared_imei=imei)

    # 3. Financial Transactions
    if not txns_df.empty:
        for _, row in txns_df.iterrows():
            src_p = _s(row.get("from_person_id"))
            dst_p = _s(row.get("to_person_id"))
            from_acct = _s(row.get("from_account"))
            to_acct = _s(row.get("to_account"))
            if not from_acct or not to_acct:
                continue
            src_ac = f"ACCT:{from_acct}"
            dst_ac = f"ACCT:{to_acct}"
            amt = _f(row.get("amount"), 0.0)
            ts = _s(row.get("timestamp"))
            _add_node(G, src_ac, "Account", from_acct)
            _add_node(G, dst_ac, "Account", to_acct)
            _add_weighted_edge(G, src_ac, dst_ac, "TRANSFERRED_TO", weight=max(0.5, amt / 50000.0), timestamp=ts, total_amount=amt)
            is_structured = 1 if (45000 <= amt < 50000) else 0
            add_p_link(
                src_p,
                dst_p,
                1.2 + (1.0 * is_structured) + min(2.0, amt / 100000.0),
                "FINANCIAL",
                txn_count=1,
                txn_amount=amt,
            )

    # 4. FIR / Police Reports via offline NER + Entity Resolution
    res_index = build_resolution_index(persons_df)
    if not firs_df.empty:
        for _, row in firs_df.iterrows():
            fir_id = _s(row.get("fir_id"))
            case_no = _s(row.get("case_number")) or fir_id
            dt = _s(row.get("date"))
            ev_type = _s(row.get("event_type")) or "incident"
            city = _s(row.get("city"))
            text = _s(row.get("report_text"))
            if not fir_id and not text:
                continue

            case_node = f"CASE:{case_no}"
            ev_node = f"EVENT:{fir_id}:{ev_type.upper()}"
            _add_node(G, case_node, "Case", case_no, fir_id=fir_id, date=dt, ipc_bns=_s(row.get("ipc_bns_section")), city=city)
            _add_node(G, ev_node, "Event", f"{ev_type.title()} ({fir_id})", date=dt, event_type=ev_type)
            _add_weighted_edge(G, ev_node, case_node, "MENTIONED_IN", weight=1.5, timestamp=dt)

            extracted = extract_entities(text, persons_df=persons_df, res_index=res_index)
            mentioned_persons: List[str] = []
            for ent in extracted["entities"]:
                etype = ent["type"]
                val = ent["value"]
                if etype == "PERSON" and ent.get("resolved_id"):
                    pid = ent["resolved_id"]
                    if pid not in mentioned_persons:
                        mentioned_persons.append(pid)
                    _add_weighted_edge(G, pid, case_node, "MENTIONED_IN", weight=2.5, timestamp=dt)
                    _add_weighted_edge(G, pid, ev_node, "MENTIONED_IN", weight=2.0, timestamp=dt)
                elif etype == "ORG":
                    org_id = f"ORG:{val}"
                    _add_node(G, org_id, "Organization", val)
                    _add_weighted_edge(G, org_id, case_node, "MENTIONED_IN", weight=1.5, timestamp=dt)
                    for pid in mentioned_persons:
                        _add_weighted_edge(G, pid, org_id, "ASSOCIATED_WITH", weight=1.5, timestamp=dt)
                elif etype == "LOCATION":
                    loc_id = f"LOC:{val}"
                    _add_node(G, loc_id, "Location", val, city=city)
                    _add_weighted_edge(G, ev_node, loc_id, "SEEN_AT", weight=1.5, timestamp=dt)
                    for pid in mentioned_persons:
                        _add_weighted_edge(G, pid, loc_id, "SEEN_AT", weight=1.2, timestamp=dt)
                elif etype == "VEHICLE":
                    veh_id = f"VEH:{val.upper()}"
                    _add_node(G, veh_id, "Vehicle", val.upper())
                    _add_weighted_edge(G, veh_id, case_node, "MENTIONED_IN", weight=1.5, timestamp=dt)

            for i in range(len(mentioned_persons)):
                for j in range(i + 1, len(mentioned_persons)):
                    u, v = mentioned_persons[i], mentioned_persons[j]
                    _add_weighted_edge(G, u, v, "ASSOCIATED_WITH", weight=2.5, timestamp=dt, reason=f"Co-mentioned in {fir_id}")
                    add_p_link(u, v, 3.0, "FIR_CO_MENTION", fir_co_mentions=1)

    # 5. Social Media Mentions
    if not social_df.empty:
        for _, row in social_df.iterrows():
            pid = _s(row.get("person_id"))
            handle = _s(row.get("handle")).lower()
            if pid and handle:
                handle_to_person[handle] = pid
        for _, row in social_df.iterrows():
            src_pid = _s(row.get("person_id"))
            ts = _s(row.get("timestamp"))
            mentions = _s(row.get("mentioned_handles")).lower()
            for m_handle in [m.strip() for m in mentions.split(",") if m.strip()]:
                tgt_pid = handle_to_person.get(m_handle)
                if src_pid and tgt_pid and src_pid != tgt_pid:
                    _add_weighted_edge(G, src_pid, tgt_pid, "ASSOCIATED_WITH", weight=1.5, timestamp=ts, reason="Social mention")
                    add_p_link(src_pid, tgt_pid, 1.5, "SOCIAL", social_mentions=1)

    # 6. Prior Criminal History & Co-Accused Links
    if not history_df.empty:
        for _, row in history_df.iterrows():
            pid = _s(row.get("person_id"))
            cno = _s(row.get("case_number"))
            if not cno:
                continue
            case_node = f"CASE:{cno}"
            _add_node(
                G,
                case_node,
                "Case",
                cno,
                year=_i(row.get("year"), 0),
                ipc_bns=_s(row.get("ipc_bns_section")),
                offense=_s(row.get("offense_category")),
                status=_s(row.get("status")),
            )
            if pid and G.has_node(pid):
                _add_weighted_edge(G, pid, case_node, "MENTIONED_IN", weight=2.0)
            co_raw = _s(row.get("co_accused_ids"))
            for co_pid in [c.strip() for c in co_raw.split(";") if c.strip()]:
                if pid and G.has_node(pid) and G.has_node(co_pid) and pid != co_pid:
                    _add_weighted_edge(G, pid, co_pid, "CO_ACCUSED", weight=4.0, reason=cno)
                    add_p_link(pid, co_pid, 4.0, "CO_ACCUSED", co_accused_cases=1)

    # 7. User-ingested entities added interactively via Entity Extraction page
    if ingested_df is not None and not ingested_df.empty:
        by_src: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for _, r in ingested_df.iterrows():
            sid = _s(r.get("source_id"))
            if sid:
                by_src[sid].append(r.to_dict())
        for src_id, ents in by_src.items():
            case_node = f"CASE:{src_id}"
            _add_node(G, case_node, "Case", src_id)
            p_in_src: List[str] = []
            for e in ents:
                etype = _s(e.get("entity_type"))
                val = _s(e.get("entity_value"))
                rpid = _s(e.get("resolved_person_id"))
                if etype == "PERSON" and rpid and G.has_node(rpid):
                    p_in_src.append(rpid)
                    _add_weighted_edge(G, rpid, case_node, "MENTIONED_IN", weight=2.5)
                elif etype == "ORG" and val:
                    oid = f"ORG:{val}"
                    _add_node(G, oid, "Organization", val)
                    _add_weighted_edge(G, oid, case_node, "MENTIONED_IN", weight=1.5)
                elif etype == "LOCATION" and val:
                    lid = f"LOC:{val}"
                    _add_node(G, lid, "Location", val)
                    _add_weighted_edge(G, case_node, lid, "SEEN_AT", weight=1.2)
            for i in range(len(p_in_src)):
                for j in range(i + 1, len(p_in_src)):
                    add_p_link(p_in_src[i], p_in_src[j], 2.5, "INGESTED_FIR", fir_co_mentions=1)

    # Build clean Person-Interaction projection Graph
    person_graph = nx.Graph()
    for nid, data in G.nodes(data=True):
        if data.get("node_type") == "Person":
            person_graph.add_node(nid, **data)

    for (u, v), meta in p_links.items():
        if person_graph.has_node(u) and person_graph.has_node(v):
            person_graph.add_edge(
                u,
                v,
                weight=round(float(meta["weight"]), 3),
                call_count=int(meta["call_count"]),
                late_night_calls=int(meta["late_night_calls"]),
                txn_count=int(meta["txn_count"]),
                txn_amount=round(float(meta["txn_amount"]), 2),
                shared_imeis=sorted(meta["shared_imeis"]),
                fir_co_mentions=int(meta["fir_co_mentions"]),
                social_mentions=int(meta["social_mentions"]),
                co_accused_cases=int(meta["co_accused_cases"]),
                channels=sorted(meta["channels"]),
            )

    return G, person_graph


def resolve_node_query(G: nx.MultiDiGraph, query: str) -> Optional[str]:
    """Resolve a person ID, node ID, or partial name/label to a node ID in G."""
    q = (query or "").strip()
    if not q:
        return None
    if G.has_node(q):
        return q
    q_low = q.lower()
    for nid, data in G.nodes(data=True):
        label = str(data.get("label") or "").lower()
        aliases = str(data.get("aliases") or "").lower()
        if q_low == label or q_low in label or q_low in aliases:
            return nid
    return None


def find_shortest_path(
    G: nx.MultiDiGraph, source_query: str, target_query: str
) -> Dict[str, Any]:
    """Find shortest undirected path between any two entities in the unified graph."""
    src = resolve_node_query(G, source_query)
    dst = resolve_node_query(G, target_query)
    if not src or not dst:
        return {"found": False, "error": "One or both entities could not be found in the graph.", "path": [], "steps": []}
    ug = nx.Graph(G)
    try:
        path = nx.shortest_path(ug, source=src, target=dst)
    except nx.NetworkXNoPath:
        return {"found": False, "error": f"No path connects {src} and {dst}.", "path": [], "steps": []}

    steps: List[Dict[str, str]] = []
    for i in range(len(path) - 1):
        u, v = path[i], path[i + 1]
        rels: List[str] = []
        if G.has_edge(u, v):
            rels.extend(d.get("rel_type", "LINKED") for d in G[u][v].values())
        if G.has_edge(v, u):
            rels.extend(d.get("rel_type", "LINKED") for d in G[v][u].values())
        steps.append(
            {
                "from_id": u,
                "from_label": str(G.nodes[u].get("label", u)),
                "from_type": str(G.nodes[u].get("node_type", "")),
                "relations": ", ".join(sorted(set(rels))),
                "to_id": v,
                "to_label": str(G.nodes[v].get("label", v)),
                "to_type": str(G.nodes[v].get("node_type", "")),
            }
        )
    return {"found": True, "path": path, "steps": steps, "hops": len(path) - 1}


def get_k_hop_neighborhood(
    G: nx.MultiDiGraph, center_id: str, k: int = 2, max_nodes: int = 120
) -> nx.MultiDiGraph:
    """Return induced k-hop subgraph around a center node, capped for responsive rendering."""
    resolved = resolve_node_query(G, center_id)
    if not resolved:
        return nx.MultiDiGraph()
    ug = nx.Graph(G)
    visited: Set[str] = {resolved}
    frontier: Set[str] = {resolved}
    for _ in range(max(1, k)):
        next_frontier: Set[str] = set()
        for n in frontier:
            neighbors = sorted(
                ug.neighbors(n),
                key=lambda nb: ug[n][nb].get("weight", 1.0),
                reverse=True,
            )
            for nb in neighbors:
                if nb not in visited:
                    visited.add(nb)
                    next_frontier.add(nb)
                if len(visited) >= max_nodes:
                    break
            if len(visited) >= max_nodes:
                break
        frontier = next_frontier
        if not frontier or len(visited) >= max_nodes:
            break
    return G.subgraph(visited).copy()


def find_common_contacts(
    G: nx.MultiDiGraph, entity_a: str, entity_b: str
) -> List[Dict[str, Any]]:
    """Find common neighbors (Persons, Phones, Locations, Cases, Orgs) between two entities."""
    na = resolve_node_query(G, entity_a)
    nb = resolve_node_query(G, entity_b)
    if not na or not nb:
        return []
    ug = nx.Graph(G)
    common = set(ug.neighbors(na)).intersection(set(ug.neighbors(nb)))
    results: List[Dict[str, Any]] = []
    for cid in sorted(common):
        data = G.nodes[cid]
        results.append(
            {
                "node_id": cid,
                "label": str(data.get("label", cid)),
                "node_type": str(data.get("node_type", "Unknown")),
            }
        )
    return results
