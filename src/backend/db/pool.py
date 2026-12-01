import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

DB_NAME="finance_analysis.db"

backend_dir = Path(__file__).resolve().parents[1]
db_path = backend_dir / "db" / DB_NAME

@contextmanager
def connection() -> Generator[sqlite3.Connection]:
    con = sqlite3.connect(db_path)
    try:
        with con:
            yield con
    finally:
        con.close()