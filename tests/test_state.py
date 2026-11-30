import pytest
from conftest import phone
from cryptography.fernet import Fernet, InvalidToken

from sniper.db import Database
from sniper.state import restore, seal


def test_encrypted_state_roundtrip_preserves_history_commands_and_outbox(db, tmp_path):
    db.store(phone())
    db.set_meta("telegram_offset", 123)
    db.set_meta("baseline:test", {"complete": True})
    db.enqueue("unique-event", "text", {"text": "private message"})
    key = Fernet.generate_key()
    path = tmp_path / "state.enc"
    seal(db, str(path), key)
    assert b"private message" not in path.read_bytes()
    assert not path.read_bytes().startswith(b"SQLite")
    fresh = Database(str(tmp_path / "restored.db"))
    restore(fresh, str(path), key)
    assert fresh.stats()["listings"] == 1
    assert fresh.stats()["pending"] == 1
    assert fresh.get_meta("telegram_offset") == 123
    assert fresh.get_meta("baseline:test")["complete"]


def test_corrupt_state_never_resets_existing_db(db, tmp_path):
    db.store(phone())
    key = Fernet.generate_key()
    path = tmp_path / "state.enc"
    seal(db, str(path), key)
    with pytest.raises(InvalidToken):
        restore(db, str(path), Fernet.generate_key())
    assert db.stats()["listings"] == 1
    path.write_bytes(b"corrupt")
    with pytest.raises(InvalidToken):
        restore(db, str(path), key)
    assert db.stats()["listings"] == 1
