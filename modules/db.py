"""SQLite persistence and query helpers for NetraGraph.

Handles schema initialization, bulk CSV loading, audit logging, and
reading unified investigation tables from ``data/netragraph.db``.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "netragraph.db"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Return a SQLite connection with row factory enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    """Create all required tables if they do not exist."""
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS persons (
            person_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            aliases TEXT,
            age INTEGER,
            area TEXT,
            city TEXT,
            occupation TEXT,
            primary_phone TEXT,
            primary_account TEXT,
            upi_id TEXT,
            vehicle_plate TEXT,
            is_synthetic INTEGER DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS cdr (
            call_id TEXT PRIMARY KEY,
            caller_id TEXT,
            caller_number TEXT,
            receiver_id TEXT,
            receiver_number TEXT,
            timestamp TEXT,
            duration_sec INTEGER,
            tower_location TEXT,
            tower_city TEXT,
            tower_lat REAL,
            tower_lon REAL,
            imei TEXT
        );

        CREATE TABLE IF NOT EXISTS transactions (
            txn_id TEXT PRIMARY KEY,
            from_account TEXT,
            from_person_id TEXT,
            to_account TEXT,
            to_person_id TEXT,
            amount REAL,
            timestamp TEXT,
            mode TEXT,
            remarks TEXT
        );

        CREATE TABLE IF NOT EXISTS fir_reports (
            fir_id TEXT PRIMARY KEY,
            case_number TEXT,
            date TEXT,
            police_station TEXT,
            city TEXT,
            event_type TEXT,
            ipc_bns_section TEXT,
            report_text TEXT
        );

        CREATE TABLE IF NOT EXISTS social_media (
            post_id TEXT PRIMARY KEY,
            platform TEXT,
            handle TEXT,
            person_id TEXT,
            timestamp TEXT,
            content TEXT,
            mentioned_handles TEXT,
            linked_phone TEXT,
            city TEXT
        );

        CREATE TABLE IF NOT EXISTS criminal_history (
            record_id TEXT PRIMARY KEY,
            person_id TEXT,
            case_number TEXT,
            year INTEGER,
            ipc_bns_section TEXT,
            offense_category TEXT,
            status TEXT,
            co_accused_ids TEXT,
            police_station TEXT
        );

        CREATE TABLE IF NOT EXISTS ingested_entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id TEXT,
            entity_type TEXT,
            entity_value TEXT,
            resolved_person_id TEXT,
            confidence REAL,
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            details TEXT
        );
        """
    )
    conn.commit()


def ensure_database_ready(force_regenerate: bool = False) -> Path:
    """Ensure SQLite database and synthetic CSV files exist and are populated."""
    from data.generate_data import generate_all_data

    required_csvs = [
        DATA_DIR / "persons.csv",
        DATA_DIR / "cdr.csv",
        DATA_DIR / "transactions.csv",
        DATA_DIR / "fir_reports.csv",
        DATA_DIR / "social_media.csv",
        DATA_DIR / "criminal_history.csv",
    ]
    missing = any(not p.exists() for p in required_csvs) or not DB_PATH.exists()
    if force_regenerate or missing:
        generate_all_data(output_dir=DATA_DIR, db_path=DB_PATH, seed=42)
    return DB_PATH


def load_table(table_name: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    """Load a SQLite table into a pandas DataFrame safely."""
    ensure_database_ready()
    valid_tables = {
        "persons",
        "cdr",
        "transactions",
        "fir_reports",
        "social_media",
        "criminal_history",
        "ingested_entities",
        "audit_log",
    }
    if table_name not in valid_tables:
        raise ValueError(f"Unsupported table: {table_name}")
    conn = get_connection(db_path)
    try:
        df = pd.read_sql_query(f"SELECT * FROM {table_name}", conn)
    finally:
        conn.close()
    return df


def load_all_datasets(db_path: Path = DB_PATH) -> Dict[str, pd.DataFrame]:
    """Return all six core investigation tables from SQLite."""
    ensure_database_ready()
    conn = get_connection(db_path)
    try:
        return {
            "persons": pd.read_sql_query("SELECT * FROM persons", conn),
            "cdr": pd.read_sql_query("SELECT * FROM cdr", conn),
            "transactions": pd.read_sql_query("SELECT * FROM transactions", conn),
            "fir_reports": pd.read_sql_query("SELECT * FROM fir_reports", conn),
            "social_media": pd.read_sql_query("SELECT * FROM social_media", conn),
            "criminal_history": pd.read_sql_query("SELECT * FROM criminal_history", conn),
        }
    finally:
        conn.close()


def append_dataframe(
    table_name: str, df: pd.DataFrame, db_path: Path = DB_PATH
) -> int:
    """Append rows from a DataFrame into an existing SQLite table (ignoring duplicates)."""
    if df.empty:
        return 0
    ensure_database_ready()
    conn = get_connection(db_path)
    inserted = 0
    try:
        init_schema(conn)
        cols = list(df.columns)
        placeholders = ", ".join(["?"] * len(cols))
        col_list = ", ".join(cols)
        sql = f"INSERT OR IGNORE INTO {table_name} ({col_list}) VALUES ({placeholders})"
        rows = [tuple(None if pd.isna(v) else v for v in row) for row in df.to_numpy()]
        cur = conn.cursor()
        before = conn.total_changes
        cur.executemany(sql, rows)
        conn.commit()
        inserted = conn.total_changes - before
    finally:
        conn.close()
    return inserted


def insert_fir_report(
    fir_id: str,
    case_number: str,
    date: str,
    police_station: str,
    city: str,
    event_type: str,
    ipc_bns_section: str,
    report_text: str,
    db_path: Path = DB_PATH,
) -> None:
    """Insert or update a single FIR report in SQLite."""
    ensure_database_ready()
    conn = get_connection(db_path)
    try:
        init_schema(conn)
        conn.execute(
            """
            INSERT OR REPLACE INTO fir_reports
            (fir_id, case_number, date, police_station, city, event_type, ipc_bns_section, report_text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fir_id,
                case_number,
                date,
                police_station,
                city,
                event_type,
                ipc_bns_section,
                report_text,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def log_audit_event(
    action: str,
    details: Dict[str, Any] | str,
    actor: str = "Investigator-MHA-01",
    db_path: Path = DB_PATH,
) -> None:
    """Write an immutable entry to the investigation audit log."""
    conn = get_connection(db_path)
    try:
        init_schema(conn)
        ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        payload = json.dumps(details) if isinstance(details, dict) else str(details)
        conn.execute(
            "INSERT INTO audit_log (timestamp, actor, action, details) VALUES (?, ?, ?, ?)",
            (ts, actor, action, payload),
        )
        conn.commit()
    finally:
        conn.close()


def get_ground_truth_ring() -> List[Dict[str, str]]:
    """Return ground-truth ring metadata for benchmark evaluation (tests/About page only)."""
    gt_path = DATA_DIR / "ground_truth_ring.json"
    if not gt_path.exists():
        ensure_database_ready()
    if gt_path.exists():
        return json.loads(gt_path.read_text(encoding="utf-8"))
    return []
