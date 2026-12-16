"""Opt-in incremental score reuse within one trusted research workspace."""

from contextlib import contextmanager
import sqlite3
from .ledger import require


class Scores:
    def __init__(self, db):
        self.db = db

    def __contains__(self, key):
        return (
            self.db.execute("SELECT 1 FROM rr_scores WHERE digest=?", (key,)).fetchone()
            is not None
        )

    def __getitem__(self, key):
        return self.db.execute(
            "SELECT value FROM rr_scores WHERE digest=?", (key,)
        ).fetchone()[0]

    def update(self, pairs):
        with self.db:
            for digest, value in pairs:
                self.db.execute(
                    "INSERT OR IGNORE INTO rr_scores VALUES (?,?)", (digest, value)
                )
                require(
                    self[digest] == value,
                    "Conflicting scores; use a distinct run identifier",
                )


@contextmanager
def memo(path):
    if path is None:
        yield None
        return
    require(path.suffix == ".rrmemo", "Use a dedicated .rrmemo file")
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    db = sqlite3.connect(path)
    try:
        if new:
            db.execute(
                "CREATE TABLE rr_scores (digest TEXT PRIMARY KEY,value REAL NOT NULL CHECK(value BETWEEN 0 AND 1))"
            )
        db.execute("SELECT digest,value FROM rr_scores LIMIT 0")
        yield Scores(db)
    except sqlite3.Error as exc:
        raise ValueError("Invalid or unavailable score memo") from exc
    finally:
        db.close()
