"""SQLite cache with per-source TTL, WAL mode, and --refresh support."""

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any

CACHE_DIR = Path.home() / ".oncoci"
CACHE_FILE = CACHE_DIR / "cache.db"
DEFAULT_TTL = 60 * 60 * 24  # 24 hours


def _connect() -> sqlite3.Connection:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    try:
        conn = sqlite3.connect(str(CACHE_FILE), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS cache (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                expires_at REAL NOT NULL
            )"""
        )
        conn.commit()
        return conn
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        # Corrupted DB — delete and recreate
        CACHE_FILE.unlink(missing_ok=True)
        conn = sqlite3.connect(str(CACHE_FILE), check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute(
            """CREATE TABLE IF NOT EXISTS cache (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                expires_at REAL NOT NULL
            )"""
        )
        conn.commit()
        return conn


def _make_key(namespace: str, target: str, indication: str) -> str:
    raw = f"{namespace}:{target.lower().strip()}:{indication.lower().strip()}"
    return hashlib.sha256(raw.encode()).hexdigest()


def get(namespace: str, target: str, indication: str, refresh: bool = False) -> Any | None:
    if refresh:
        return None
    conn = _connect()
    key = _make_key(namespace, target, indication)
    row = conn.execute(
        "SELECT value, expires_at FROM cache WHERE key = ?", (key,)
    ).fetchone()
    conn.close()
    if row is None:
        return None
    value, expires_at = row
    if time.time() > expires_at:
        return None
    return json.loads(value)


def set(namespace: str, target: str, indication: str, value: Any, ttl: int = DEFAULT_TTL) -> None:
    conn = _connect()
    key = _make_key(namespace, target, indication)
    conn.execute(
        "INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)",
        (key, json.dumps(value), time.time() + ttl),
    )
    conn.commit()
    conn.close()
