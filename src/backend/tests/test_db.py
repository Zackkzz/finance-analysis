import sqlite3
from contextlib import contextmanager

from backend.route.schemas import StockSnapshot
from backend.service.db import (
    StockSnapshotRepository,
    create_table,
)
from backend.service.schemas import PricePoint


def _connection_factory(database_path):
    @contextmanager
    def connect():
        con = sqlite3.connect(database_path)
        try:
            with con:
                yield con
        finally:
            con.close()

    return connect


def test_stock_snapshot_repository_round_trips_per_symbol_and_deletes_one(tmp_path):
    connect = _connection_factory(tmp_path / "test.db")
    create_table(connect)
    repository = StockSnapshotRepository(connect)
    snapshot = StockSnapshot(
        currency="USD",
        financialCurrency="USD",
        prices=[PricePoint(date="2026-12-04", close=12.5, volume=100.0)],
        metrics={"marketCap": 250.0},
    )

    repository.insert("WTC.AX", snapshot)
    repository.insert(
        "AAPL",
        snapshot.model_copy(update={"currency": "USD"}),
    )

    assert repository.get("WTC.AX") == snapshot
    assert repository.get("AAPL") == snapshot.model_copy(update={"currency": "USD"})
    assert repository.get("MISSING") is None

    repository.delete("WTC.AX")
    assert repository.get("WTC.AX") is None
    assert repository.get("AAPL") == snapshot.model_copy(update={"currency": "USD"})

