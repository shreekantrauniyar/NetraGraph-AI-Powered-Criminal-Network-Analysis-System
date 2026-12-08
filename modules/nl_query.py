"""Rule-based Natural-Language Investigation Query Parser (100% offline).

Supports plain-English queries over the NetraGraph knowledge graph, CDR,
financial transactions, FIRs, and anomaly detectors with optional
ANTHROPIC_API_KEY enrichment when explicitly configured in the environment.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any, Dict, List

import networkx as nx
import pandas as pd

from modules.graph_builder import find_common_contacts, find_shortest_path, resolve_node_query


def _optional_anthropic_summary(query: str, structured_context: str) -> str:
    """Optionally enhance answer with Claude if ANTHROPIC_API_KEY is set."""
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        return ""
    try:
        payload = json.dumps(
            {
                "model": "claude-3-5-haiku-latest",
                "max_tokens": 220,
                "messages": [
                    {
                        "role": "user",
                        "content": (
                            "You are a concise Indian police intelligence analyst. "
                            "Summarize the query result in 2-3 clear sentences based ONLY on the facts below.\n\n"
                            f"Query: {query}\nFacts:\n{structured_context[:2500]}"
                        ),
                    }
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://api.anthropic.com/v1/messages",
            data=payload,
            headers={
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            blocks = data.get("content", [])
            if blocks and isinstance(blocks[0], dict):
                return str(blocks[0].get("text", "")).strip()
    except Exception:
        return ""
    return ""


def execute_nl_query(
    query: str,
    datasets: Dict[str, pd.DataFrame],
    G: nx.MultiDiGraph,
    person_graph: nx.Graph,
    analytics: Dict[str, Any],
) -> Dict[str, Any]:
    """Parse an investigator's natural-language query and return structured evidence."""
    q = (query or "").strip()
    if not q:
        return {
            "intent": "EMPTY",
            "answer": "Please enter a query such as 'show top 5 key actors', 'who is connected to Vikramjit Singh Gill', or 'path between Vikramjit Singh Gill and Farhan Siddiqui'.",
            "table": pd.DataFrame(),
        }

    q_low = q.lower()
    suspect_df: pd.DataFrame = analytics["suspect_table"]
    txns_df: pd.DataFrame = datasets.get("transactions", pd.DataFrame())
    firs_df: pd.DataFrame = datasets.get("fir_reports", pd.DataFrame())

    # 1. Shortest path: "path between A and B"
    m_path = re.search(r"path\s+between\s+(.+?)\s+and\s+(.+)", q, re.I)
    if m_path:
        a, b = m_path.group(1).strip(" ?."), m_path.group(2).strip(" ?.")
        res = find_shortest_path(G, a, b)
        if res["found"]:
            steps_df = pd.DataFrame(res["steps"])
            ans = f"Shortest path between **{a}** and **{b}** takes **{res['hops']} hop(s)**."
            llm = _optional_anthropic_summary(q, steps_df.to_string(index=False))
            return {"intent": "SHORTEST_PATH", "answer": llm or ans, "table": steps_df}
        return {"intent": "SHORTEST_PATH", "answer": res["error"], "table": pd.DataFrame()}

    # 2. Common contacts: "common contacts between A and B"
    m_common = re.search(r"common\s+(?:contacts|links|neighbors)\s+(?:between\s+)?(.+?)\s+and\s+(.+)", q, re.I)
    if m_common:
        a, b = m_common.group(1).strip(" ?."), m_common.group(2).strip(" ?.")
        common = find_common_contacts(G, a, b)
        df = pd.DataFrame(common)
        ans = f"Found **{len(df)}** common contact(s)/entity node(s) linking **{a}** and **{b}**."
        return {"intent": "COMMON_CONTACTS", "answer": ans, "table": df}

    # 3. Who is connected to <name>
    m_conn = re.search(r"(?:who\s+is\s+connected\s+to|connections\s+(?:of|for)|associates\s+of|neighbors\s+of)\s+(.+)", q, re.I)
    if m_conn:
        target = m_conn.group(1).strip(" ?.")
        nid = resolve_node_query(G, target)
        if not nid:
            return {"intent": "CONNECTIONS", "answer": f"No entity matching '{target}' found.", "table": pd.DataFrame()}
        label = str(G.nodes[nid].get("label", nid))
        rows: List[Dict[str, Any]] = []
        if person_graph.has_node(nid):
            for nb in person_graph.neighbors(nid):
                edge = person_graph[nid][nb]
                risk_row = suspect_df[suspect_df["person_id"] == nb]
                risk_val = float(risk_row.iloc[0]["risk_score"]) if not risk_row.empty else 0.0
                rows.append(
                    {
                        "person_id": nb,
                        "name": str(person_graph.nodes[nb].get("label", nb)),
                        "risk_score": risk_val,
                        "channels": ", ".join(edge.get("channels", [])),
                        "calls": edge.get("call_count", 0),
                        "txn_amount_rs": edge.get("txn_amount", 0.0),
                        "shared_imeis": ", ".join(edge.get("shared_imeis", [])),
                        "weight": edge.get("weight", 0.0),
                    }
                )
        else:
            ug = nx.Graph(G)
            for nb in ug.neighbors(nid):
                rows.append(
                    {
                        "node_id": nb,
                        "label": str(G.nodes[nb].get("label", nb)),
                        "node_type": str(G.nodes[nb].get("node_type", "")),
                    }
                )
        df = pd.DataFrame(rows)
        if not df.empty and "weight" in df.columns:
            df = df.sort_values("weight", ascending=False).reset_index(drop=True)
        ans = f"**{label} ({nid})** has **{len(df)}** direct connected entity/person node(s)."
        llm = _optional_anthropic_summary(q, df.head(10).to_string(index=False)) if not df.empty else ""
        return {"intent": "CONNECTIONS", "answer": llm or ans, "table": df}

    # 4. Top N key actors / suspects / kingpin
    m_top = re.search(r"top\s+(\d+)\s+(?:key\s+actors|suspects|actors|risk)", q_low)
    if m_top or any(k in q_low for k in ("key actor", "top suspect", "kingpin", "highest risk")):
        n = int(m_top.group(1)) if m_top else 5
        n = max(1, min(n, 50))
        cols = ["person_id", "name", "predicted_role", "risk_score", "key_actor_score", "priority", "community_id", "investigation_lead"]
        df = suspect_df[cols].head(n)
        ans = f"Top **{n}** Key Actors ranked by Composite Risk & Key Actor Score:"
        llm = _optional_anthropic_summary(q, df.to_string(index=False))
        return {"intent": "TOP_ACTORS", "answer": llm or ans, "table": df}

    # 5. Transactions above X (optionally from/to account or name)
    m_txn = re.search(r"transactions?\s+(?:above|over|>|greater\s+than)\s+(?:rs\.?|inr)?\s*([\d,]+)(?:\s+(?:from|by|to)\s+(.+))?", q, re.I)
    if m_txn:
        if txns_df.empty:
            return {"intent": "TRANSACTIONS", "answer": "No financial transactions are currently loaded.", "table": pd.DataFrame()}
        threshold = float(m_txn.group(1).replace(",", ""))
        who = m_txn.group(2).strip(" ?.") if m_txn.group(2) else ""
        sub = txns_df[txns_df["amount"] >= threshold].copy()
        if who:
            nid = resolve_node_query(G, who)
            who_low = who.lower()
            from_ac = sub["from_account"].fillna("").astype(str).str.lower()
            to_ac = sub["to_account"].fillna("").astype(str).str.lower()
            if nid:
                sub = sub[(sub["from_person_id"] == nid) | (sub["to_person_id"] == nid) | (from_ac == who_low) | (to_ac == who_low)]
            else:
                sub = sub[from_ac.str.contains(who_low, regex=False) | to_ac.str.contains(who_low, regex=False)]
        sub = sub.sort_values("amount", ascending=False).head(50)
        ans = f"Found **{len(sub)}** transaction(s) >= Rs. {threshold:,.0f}" + (f" matching '{who}'." if who else ".")
        return {"intent": "TRANSACTIONS", "answer": ans, "table": sub}

    # 6. Detector shortcuts: burner phones, circular flows, structuring, repeat offenders
    if "burner" in q_low or "imei" in q_low:
        df = analytics["burner_phones"]["imei_table"]
        return {"intent": "BURNER_PHONES", "answer": f"Detected **{len(df)}** suspicious IMEIs with multi-SIM rotation or cross-suspect sharing.", "table": df}
    if "circular" in q_low or "cycle" in q_low or "hawala" in q_low or "loop" in q_low:
        df = analytics["circular_flows"]
        return {"intent": "CIRCULAR_FLOWS", "answer": f"Detected **{len(df)}** circular money-laundering cycle(s).", "table": df}
    if "structur" in q_low or "smurf" in q_low:
        df = analytics["structuring"]
        return {"intent": "STRUCTURING", "answer": f"Detected **{len(df)}** accounts receiving structured sub-Rs. 50,000 deposits.", "table": df}
    if "repeat" in q_low or "history" in q_low:
        df = analytics["repeat_offenders"]
        return {"intent": "REPEAT_OFFENDERS", "answer": f"Identified **{len(df)}** multi-case repeat offenders.", "table": df}

    # 7. FIR keyword search fallback
    tokens = [t for t in re.findall(r"[a-zA-Z0-9_-]{3,}", q_low) if t not in {"show", "find", "list", "all", "the", "with", "from", "mentioning", "firs", "fir", "about", "reports"}]
    if tokens and not firs_df.empty:
        mask = firs_df["report_text"].fillna("").astype(str).str.lower().apply(lambda txt: any(tok in txt for tok in tokens))
        matched = firs_df[mask][["fir_id", "case_number", "date", "city", "event_type", "ipc_bns_section", "report_text"]].head(25)
        if not matched.empty:
            return {"intent": "FIR_SEARCH", "answer": f"Found **{len(matched)}** FIR report(s) matching `{', '.join(tokens)}`.", "table": matched}

    # Final graceful fallback
    return {
        "intent": "HELP",
        "answer": (
            "No exact match found. Try queries like:\n"
            "- `show top 5 key actors`\n"
            "- `who is connected to Vikramjit Singh Gill`\n"
            "- `path between Vikramjit Singh Gill and Farhan Siddiqui`\n"
            "- `common contacts between Mohammed Irfan Khan and Sandeep Kulkarni`\n"
            "- `transactions above 50000 from ACCT9001001009`\n"
            "- `show circular flows` / `show burner phones`"
        ),
        "table": pd.DataFrame(),
    }
