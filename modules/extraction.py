"""Offline-capable Entity Extraction & Entity Resolution for NetraGraph.

Combines spaCy NER (when ``en_core_web_sm`` is available) with Indian-domain
regular expressions and gazetteers so extraction works 100% offline with zero
API keys or internet access. Includes fuzzy alias resolution (``rapidfuzz`` with
``difflib`` fallback) to merge spelling variants such as ``Mohd Irfan`` and
``Mohammed Irfan Khan``.
"""

from __future__ import annotations

import html
import re
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

try:
    import spacy  # type: ignore

    try:
        _SPACY_NLP = spacy.load("en_core_web_sm")
        _SPACY_WARNING = ""
    except Exception:
        _SPACY_NLP = None
        _SPACY_WARNING = "spaCy model 'en_core_web_sm' is missing — running offline regex + gazetteer fallback."
except Exception:
    _SPACY_NLP = None
    _SPACY_WARNING = "spaCy is not installed — running offline regex + gazetteer fallback."

try:
    from rapidfuzz import fuzz as _rf_fuzz  # type: ignore
except Exception:
    _rf_fuzz = None


def get_spacy_warning() -> str:
    """Return a one-line warning if spaCy or en_core_web_sm is unavailable."""
    return _SPACY_WARNING


ENTITY_COLORS: Dict[str, str] = {
    "PERSON": "#38BDF8",
    "ORG": "#A78BFA",
    "LOCATION": "#34D399",
    "PHONE": "#FBBF24",
    "VEHICLE": "#F472B6",
    "BANK_ACCOUNT": "#60A5FA",
    "UPI_ID": "#2DD4BF",
    "DATE": "#94A3B8",
    "EVENT": "#F87171",
}

GAZETTEER_LOCATIONS: List[str] = [
    "Indiranagar 100ft Rd", "Indiranagar", "Shivajinagar Bus Stand", "Shivajinagar",
    "Yeshwanthpur TTMC", "Yeshwanthpur", "Chickpet Market Hub", "Chickpet",
    "Koramangala 4th Block", "Koramangala", "Whitefield ITPL", "Whitefield",
    "Electronic City Phase 1", "Electronic City", "KR Market Flyover", "KR Market",
    "Majestic Railway Yard", "Majestic", "Yelahanka Old Town", "Yelahanka",
    "Mangaluru New Port", "Mangaluru", "Hampankatta Junction", "Hubballi Old Yard",
    "Hubballi", "Mysuru KR Circle", "Mysuru", "Hebbal Industrial Area",
    "Andheri West Link Rd", "Andheri West", "Fort Ballard Pier", "Mumbai",
    "Banjara Hills Rd 12", "Banjara Hills", "Begum Bazar Trade Hub", "Begum Bazar",
    "Hyderabad", "Bengaluru", "Chennai", "Pune", "Link Road", "Gate 4",
]

GAZETTEER_ORGS: List[str] = [
    "Deccan Logistics Pvt Ltd", "Coastal Cargo Agency", "Metro Forex Traders",
    "Agarwal Traders", "Parekh Forex", "Apex Pharma Chem",
    "Deccan Horizon Exports", "NCB", "Karnataka Police", "Bengaluru EOW",
]

EVENT_KEYWORDS: Dict[str, List[str]] = {
    "arrest": ["arrest", "arrested", "detained", "pakda", "custody", "apprehended"],
    "seizure": ["seizure", "seized", "recovered", "confiscated", "mdma", "contraband", "precursor", "cash seizure", "mili"],
    "smuggling": ["smuggling", "smuggled", "parcel", "consignment", "cargo", "crate", "crates", "containers", "burner sim"],
    "extortion": ["extortion", "hafta", "wasooli", "protection money", "dhamki", "intimidation", "demanded"],
    "fraud": ["fraud", "hawala", "shell", "fictitious", "bogus", "layering", "structured", "phishing", "circular", "pmla", "sub-50k"],
    "assault": ["assault", "assaulting", "scuffle", "injured", "injuries", "fight"],
    "murder": ["murder", "homicide", "killed", "fatal", "body found"],
    "theft": ["theft", "stolen", "burglary", "shutter lock broken"],
}

REGEX_PATTERNS: List[Tuple[str, re.Pattern[str], float]] = [
    ("PHONE", re.compile(r"(?<![A-Za-z0-9])(?:\+91[\-\s]?|0)?[6-9]\d{4}[\-\s]?\d{5}\b"), 0.96),
    ("VEHICLE", re.compile(r"\b[A-Z]{2}[\-\s]?\d{1,2}[\-\s]?[A-Z]{1,3}[\-\s]?\d{4}\b"), 0.95),
    ("UPI_ID", re.compile(r"\b[a-zA-Z0-9._\-]{3,}@(?:okicici|okhdfcbank|oksbi|okaxis|ybl|ibl|paytm|upi)\b", re.I), 0.95),
    ("BANK_ACCOUNT", re.compile(r"\b(?:ACCT\d{6,14}|\d{11,16})\b"), 0.93),
    ("DATE", re.compile(
        r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})\b",
        re.I,
    ), 0.92),
]

# Common Indian person honorific / name pattern for unseen names when spaCy isn't installed
NAME_FALLBACK_RE = re.compile(
    r"\b([A-Z][a-z]{2,}(?:\s+(?:Singh|Kumar|Khan|Shetty|Gowda|Nair|Verma|Parekh|Agarwal|Siddiqui|Kulkarni|Pasha|Babu|Hegde|Rao|Qureshi|Sharma|Patel|Reddy|Joshi|Mehta|Das|Iyer))+)\b"
)


def _normalize_name(name: str) -> str:
    """Normalize common Indian spelling variants for fuzzy resolution."""
    s = re.sub(r"[^a-z0-9\s]", " ", (name or "").lower())
    replacements = {
        "mohd": "mohammed",
        "md": "mohammed",
        "mohamad": "mohammed",
        "muhammad": "mohammed",
    }
    tokens = [replacements.get(tok, tok) for tok in s.split()]
    return " ".join(tokens)


def _fuzzy_score(a: str, b: str) -> float:
    """Return 0-100 similarity score using rapidfuzz or difflib fallback."""
    na, nb = _normalize_name(a), _normalize_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 100.0
    if _rf_fuzz is not None:
        return float(max(_rf_fuzz.token_sort_ratio(na, nb), _rf_fuzz.partial_ratio(na, nb) * 0.92))
    return SequenceMatcher(None, na, nb).ratio() * 100.0


def build_resolution_index(persons_df: Optional[pd.DataFrame] = None) -> Dict[str, Any]:
    """Build lookup tables for fast, accurate entity resolution."""
    if persons_df is None or persons_df.empty:
        return {"names": [], "phones": {}, "accounts": {}, "upis": {}, "vehicles": {}}

    names: List[Tuple[str, str, str]] = []
    phones: Dict[str, str] = {}
    accounts: Dict[str, str] = {}
    upis: Dict[str, str] = {}
    vehicles: Dict[str, str] = {}

    def _safe_str(val: Any) -> str:
        return "" if val is None or pd.isna(val) else str(val).strip()

    for _, row in persons_df.iterrows():
        pid = _safe_str(row.get("person_id"))
        canonical = _safe_str(row.get("name"))
        if not pid or not canonical:
            continue
        names.append((canonical, pid, canonical))
        aliases_raw = _safe_str(row.get("aliases"))
        for al in [a.strip() for a in aliases_raw.split(";") if a.strip()]:
            names.append((al, pid, canonical))
        ph = re.sub(r"\D", "", _safe_str(row.get("primary_phone")))[-10:]
        if ph:
            phones[ph] = pid
        acct = _safe_str(row.get("primary_account")).upper()
        if acct:
            accounts[acct] = pid
        upi = _safe_str(row.get("upi_id")).lower()
        if upi:
            upis[upi] = pid
        veh = re.sub(r"[\s\-]", "", _safe_str(row.get("vehicle_plate"))).upper()
        if veh:
            vehicles[veh] = pid

    return {
        "names": names,
        "phones": phones,
        "accounts": accounts,
        "upis": upis,
        "vehicles": vehicles,
    }


def resolve_person_name(
    raw_name: str, res_index: Dict[str, Any], threshold: float = 80.0
) -> Tuple[Optional[str], Optional[str], float]:
    """Fuzzy-match a person mention against canonical names and aliases."""
    best_pid: Optional[str] = None
    best_canon: Optional[str] = None
    best_score = 0.0
    for candidate, pid, canon in res_index.get("names", []):
        score = _fuzzy_score(raw_name, candidate)
        if score > best_score:
            best_score = score
            best_pid = pid
            best_canon = canon
    if best_score >= threshold:
        return best_pid, best_canon, round(best_score / 100.0, 3)
    return None, None, 0.0


def classify_events(text: str) -> List[Dict[str, Any]]:
    """Rule-based Indian crime-event classifier returning matched event categories."""
    lower = (text or "").lower()
    events: List[Dict[str, Any]] = []
    for ev_label, kws in EVENT_KEYWORDS.items():
        hits = [kw for kw in kws if re.search(rf"\b{re.escape(kw)}\b", lower)]
        if hits:
            conf = min(0.98, 0.70 + 0.08 * len(hits))
            events.append(
                {
                    "event": ev_label,
                    "triggers": hits,
                    "confidence": round(conf, 2),
                }
            )
    events.sort(key=lambda x: x["confidence"], reverse=True)
    return events


def extract_entities(
    text: str,
    persons_df: Optional[pd.DataFrame] = None,
    res_index: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Extract entities, events, resolved links, and highlighted HTML from text."""
    if not text or not text.strip():
        return {
            "entities": [],
            "events": [],
            "resolved_links": [],
            "highlighted_html": "",
            "engine": "spacy+regex+gazetteer" if _SPACY_NLP else "regex+gazetteer (offline fallback)",
        }

    if res_index is None:
        res_index = build_resolution_index(persons_df)

    spans: List[Dict[str, Any]] = []

    def add_span(start: int, end: int, label: str, value: str, conf: float, source: str) -> None:
        if start < 0 or end <= start:
            return
        overlapping = [
            existing for existing in spans
            if not (end <= existing["start"] or start >= existing["end"])
        ]
        if any(existing["confidence"] >= conf for existing in overlapping):
            return
        for existing in overlapping:
            spans.remove(existing)
        spans.append(
            {
                "start": start,
                "end": end,
                "type": label,
                "value": value.strip(),
                "confidence": round(float(conf), 2),
                "source": source,
                "resolved_id": None,
                "resolved_name": None,
            }
        )

    # 1. Regex extractors (high precision)
    for label, pattern, conf in REGEX_PATTERNS:
        for m in pattern.finditer(text):
            add_span(m.start(), m.end(), label, m.group(0), conf, "regex")

    # 2. Gazetteer ORGs & LOCATIONs
    for org in sorted(GAZETTEER_ORGS, key=len, reverse=True):
        for m in re.finditer(rf"\b{re.escape(org)}\b", text, re.I):
            add_span(m.start(), m.end(), "ORG", m.group(0), 0.91, "gazetteer")

    for loc in sorted(GAZETTEER_LOCATIONS, key=len, reverse=True):
        for m in re.finditer(rf"\b{re.escape(loc)}\b", text, re.I):
            add_span(m.start(), m.end(), "LOCATION", m.group(0), 0.90, "gazetteer")

    # 3. Known Persons & Aliases gazetteer match (catches exact & alias spans like "Mohd Irfan")
    known_candidates = sorted(
        {cand for cand, _, _ in res_index.get("names", []) if len(cand) >= 4},
        key=len,
        reverse=True,
    )
    for cand in known_candidates:
        for m in re.finditer(rf"\b{re.escape(cand)}\b", text, re.I):
            add_span(m.start(), m.end(), "PERSON", m.group(0), 0.94, "alias_gazetteer")

    # 4. Optional spaCy NER enrichment
    if _SPACY_NLP is not None:
        doc = _SPACY_NLP(text)
        spacy_map = {"PERSON": "PERSON", "ORG": "ORG", "GPE": "LOCATION", "LOC": "LOCATION", "FAC": "LOCATION"}
        for ent in doc.ents:
            mapped = spacy_map.get(ent.label_)
            if mapped:
                add_span(ent.start_char, ent.end_char, mapped, ent.text, 0.84, "spacy")

    # 5. Regex fallback for unseen Indian names
    for m in NAME_FALLBACK_RE.finditer(text):
        add_span(m.start(), m.end(), "PERSON", m.group(0), 0.78, "name_pattern")

    # 6. Event trigger spans
    lower_text = text.lower()
    events = classify_events(text)
    for ev in events:
        for trig in ev["triggers"]:
            for m in re.finditer(rf"\b{re.escape(trig)}\b", lower_text):
                add_span(m.start(), m.end(), "EVENT", text[m.start():m.end()], ev["confidence"], f"event:{ev['event']}")

    # 7. Entity Resolution against known registry
    resolved_persons: List[str] = []
    for sp in spans:
        etype = sp["type"]
        val = sp["value"]
        if etype == "PERSON":
            pid, canon, rconf = resolve_person_name(val, res_index)
            if pid:
                sp["resolved_id"] = pid
                sp["resolved_name"] = canon
                sp["confidence"] = round(max(sp["confidence"], rconf), 2)
                if pid not in resolved_persons:
                    resolved_persons.append(pid)
        elif etype == "PHONE":
            digits = re.sub(r"\D", "", val)[-10:]
            pid = res_index["phones"].get(digits)
            if pid:
                sp["resolved_id"] = pid
        elif etype == "BANK_ACCOUNT":
            pid = res_index["accounts"].get(val.upper())
            if pid:
                sp["resolved_id"] = pid
        elif etype == "UPI_ID":
            pid = res_index["upis"].get(val.lower())
            if pid:
                sp["resolved_id"] = pid
        elif etype == "VEHICLE":
            veh_key = re.sub(r"[\s\-]", "", val).upper()
            pid = res_index["vehicles"].get(veh_key)
            if pid:
                sp["resolved_id"] = pid

    spans.sort(key=lambda x: x["start"])

    # Link co-occurring assets to resolved persons in the same text
    resolved_links: List[Dict[str, str]] = []
    asset_spans = [s for s in spans if s["type"] in ("PHONE", "VEHICLE", "BANK_ACCOUNT", "UPI_ID", "ORG", "LOCATION")]
    if resolved_persons:
        for asp in asset_spans:
            owner_id = asp.get("resolved_id") or resolved_persons[0]
            resolved_links.append(
                {
                    "person_id": owner_id,
                    "entity_type": asp["type"],
                    "entity_value": asp["value"],
                    "link_type": "OWNED_OR_LINKED" if asp.get("resolved_id") else "CO_MENTIONED",
                }
            )

    # Build colour-coded highlighted HTML
    parts: List[str] = []
    cursor = 0
    for sp in spans:
        if sp["start"] > cursor:
            parts.append(html.escape(text[cursor : sp["start"]]))
        color = ENTITY_COLORS.get(sp["type"], "#64748B")
        badge = sp["type"]
        if sp.get("resolved_id"):
            badge = f"{sp['type']} → {sp['resolved_id']}"
        snippet = html.escape(text[sp["start"] : sp["end"]])
        parts.append(
            f'<span style="background:{color}1A;border-bottom:2px solid {color};color:#F8FAFC;'
            f'padding:1px 5px;border-radius:3px;margin:0 1px;display:inline-block;">'
            f'{snippet} <sup style="color:{color};font-weight:600;font-size:10px;letter-spacing:0.03em;">{html.escape(badge)}</sup></span>'
        )
        cursor = sp["end"]
    if cursor < len(text):
        parts.append(html.escape(text[cursor:]))

    highlighted_html = (
        '<div style="line-height:1.9;font-size:14.5px;background:#111827;padding:18px 20px;'
        'border-radius:8px;border:1px solid #1E293B;color:#E2E8F0;">'
        + "".join(parts)
        + "</div>"
    )

    return {
        "entities": spans,
        "events": events,
        "resolved_links": resolved_links,
        "highlighted_html": highlighted_html,
        "engine": "spacy+regex+gazetteer" if _SPACY_NLP else "regex+gazetteer (offline fallback)",
    }
