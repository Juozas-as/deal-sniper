"""Authenticated, encrypted SQLite snapshots for ephemeral scheduled runners."""

from __future__ import annotations

import gzip
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from cryptography.fernet import Fernet

from .db import Database


def seal(db: Database, destination: str, key: bytes) -> None:
    with tempfile.TemporaryDirectory(dir=Path(db.path).parent) as scratch:
        snapshot = Path(scratch) / "snapshot.db"
        db.backup(str(snapshot))
        payload = Fernet(key).encrypt(gzip.compress(snapshot.read_bytes()))
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_suffix(target.suffix + ".tmp")
        temp.write_bytes(payload)
        os.replace(temp, target)


def restore(db: Database, source: str, key: bytes) -> None:
    payload = Fernet(key).decrypt(Path(source).read_bytes())
    restored = gzip.decompress(payload)
    if not restored.startswith(b"SQLite format 3\x00"):
        raise ValueError("Netinkamas SQLite snapshot")
    # Verify a separate file before touching the current database.
    target = Path(db.path)
    temp = target.with_suffix(".restore.tmp")
    try:
        temp.write_bytes(restored)
        with closing(sqlite3.connect(temp)) as connection:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Sugadinta bazė")
        for suffix in ("-wal", "-shm"):
            Path(str(target) + suffix).unlink(missing_ok=True)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
