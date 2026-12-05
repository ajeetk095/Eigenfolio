"""Two-tier cache: in-memory (dict) + on-disk Parquet snapshot store.

Snapshots are immutable and referenced by simulation runs for reproducibility.
Content-hashed keys; TTL applies only to L1.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd

SNAPSHOT_DIR = Path(__file__).resolve().parents[1] / "data" / "snapshots"
SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)

_L1: dict = {}


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()[:16]


def cache_get(key: str, ttl: int) -> Optional[Any]:
    item = _L1.get(key)
    if item and (time.time() - item["t"]) < ttl:
        return item["data"]
    # L2: snapshot
    snap = SNAPSHOT_DIR / f"{_hash_key(key)}.parquet"
    meta = SNAPSHOT_DIR / f"{_hash_key(key)}.json"
    if snap.exists() and meta.exists():
        try:
            m = json.loads(meta.read_text())
            if time.time() - m.get("t", 0) < ttl:
                return pd.read_parquet(snap)
        except Exception:  # noqa: BLE001
            return None
    return None


def cache_put(key: str, data: Any, ttl: int, persist: bool = False) -> None:
    _L1[key] = {"data": data, "t": time.time()}
    if persist and isinstance(data, pd.DataFrame):
        h = _hash_key(key)
        try:
            data.to_parquet(SNAPSHOT_DIR / f"{h}.parquet", index=True)
            (SNAPSHOT_DIR / f"{h}.json").write_text(
                json.dumps({"key": key, "t": time.time(), "ttl": ttl})
            )
        except Exception:  # noqa: BLE001
            pass


def cache_clear() -> int:
    n = len(_L1)
    _L1.clear()
    return n


def snapshot_hash(df: pd.DataFrame) -> str:
    """Content hash for a DataFrame snapshot (for reproducibility)."""
    try:
        return hashlib.sha256(pd.util.hash_pandas_object(df, index=True).values.tobytes()).hexdigest()
    except Exception:  # noqa: BLE001
        return hashlib.sha256(str(df.shape).encode()).hexdigest()
