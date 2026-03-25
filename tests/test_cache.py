"""Tests for oncoci.cache."""

import time

import pytest

from oncoci import cache


def test_cache_miss_returns_none():
    result = cache.get("trials", "EGFR", "NSCLC")
    assert result is None


def test_cache_set_and_hit():
    data = [{"nct_id": "NCT123", "drug_name": "Osimertinib"}]
    cache.set("trials", "EGFR", "NSCLC", data)
    result = cache.get("trials", "EGFR", "NSCLC")
    assert result == data


def test_cache_ttl_expired(monkeypatch):
    data = {"key": "value"}
    cache.set("trials", "EGFR", "NSCLC", data, ttl=1)
    # Fast-forward time — capture original before patching
    real_time = time.time
    monkeypatch.setattr(time, "time", lambda: real_time() + 10)
    result = cache.get("trials", "EGFR", "NSCLC")
    assert result is None


def test_cache_refresh_bypasses_cache():
    data = {"key": "value"}
    cache.set("trials", "EGFR", "NSCLC", data)
    result = cache.get("trials", "EGFR", "NSCLC", refresh=True)
    assert result is None


def test_cache_wal_mode():
    """New DB should have WAL journal mode enabled."""
    conn = cache._connect()
    row = conn.execute("PRAGMA journal_mode").fetchone()
    conn.close()
    assert row[0] == "wal"


def test_cache_corrupted_db_recreates(tmp_path, monkeypatch):
    cache_file = tmp_path / "cache.db"
    cache_file.write_bytes(b"not a valid sqlite database")
    monkeypatch.setattr("oncoci.cache.CACHE_FILE", cache_file)
    monkeypatch.setattr("oncoci.cache.CACHE_DIR", tmp_path)

    # Should not raise — corrupted DB gets deleted and recreated
    conn = cache._connect()
    conn.close()
    assert cache_file.exists()


def test_cache_key_is_case_insensitive():
    data = [{"drug": "test"}]
    cache.set("trials", "egfr", "nsclc", data)
    assert cache.get("trials", "EGFR", "NSCLC") == data
    assert cache.get("trials", "Egfr", "Nsclc") == data
