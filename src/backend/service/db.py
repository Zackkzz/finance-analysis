import json
import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import TypeVar

from pydantic import BaseModel

import yfinance as yf

from backend.db.pool import connection
from backend.db.schemas import history
from backend.route.schemas import StockSnapshot

CREATE_HISTORY_QUERY="""
    CREATE TABLE IF NOT EXISTS history (
        date_time DATETIME not NULL,
        open_price FLOAT,
        high_price FLOAT,
        low_price FLOAT,
        close_price FLOAT,
        volume INT,
        dividends FLOAT,
        stock_splits FLOAT
    );
"""

INSERT_HISTORY_QUERY="""
    INSERT INTO history
        (date_time, open_price, high_price, low_price, close_price, volume, dividends, stock_splits)
    VALUES
        (:date_time, :open_price, :high_price, :low_price, :close_price, :volume, :dividends, :stock_splits);
"""

GET_HISTORY_QUERY="""
    SELECT * FROM history;
"""

DELETE_HISTORY_QUERY="""DELETE FROM history;"""

CREATE_STOCKSNAPSHOT_QUERY = """
    CREATE TABLE IF NOT EXISTS stocksnapshot (
        symbol TEXT PRIMARY KEY,
        currency TEXT NOT NULL,
        financial_currency TEXT,
        prices TEXT NOT NULL,
        metrics TEXT NOT NULL
    );
"""

INSERT_STOCKSNAPSHOT_QUERY="""
    INSERT INTO stocksnapshot
        (symbol, currency, financial_currency, prices, metrics)
    VALUES
        (:symbol, :currency, :financial_currency, :prices, :metrics)
    ON CONFLICT(symbol) DO UPDATE SET
        currency = excluded.currency,
        financial_currency = excluded.financial_currency,
        prices = excluded.prices,
        metrics = excluded.metrics;
"""

GET_STOCKSNAPSHOT_QUERY = """
    SELECT currency, financial_currency, prices, metrics
    FROM stocksnapshot
    WHERE symbol = :symbol;
"""

DELETE_STOCKSNAPSHOT_QUERY = "DELETE FROM stocksnapshot WHERE symbol = :symbol;"

ConnectionFactory = Callable[[], AbstractContextManager[sqlite3.Connection]]

def add_history(symbol: str):
    ticker = yf.Ticker(ticker=symbol)
    data = ticker.history(period="60d", interval="1h")
    df = data
    df = df.reset_index()
    df['Date'] = df["Datetime"].dt.tz_convert("UTC")
    df = df.rename(columns={
        "Open": "open_price",
        "High": "high_price",
        "Low": "low_price",
        "Close": "close_price",
        "Volume": "volume",
        "Dividends": "dividends",
        "Stock Splits": "stock_splits",
        "Date": "date_time"
    })
    df = df.drop(columns="Datetime")
    records = df.to_dict(orient="records")

    for record in records:
        record["date_time"] = record["date_time"].isoformat(timespec="seconds")
    history = HistoryRepository()
    history.insert(records)

def create_table(connect: ConnectionFactory = connection) -> None:
    with connect() as con:
        con.execute(CREATE_HISTORY_QUERY)
        con.execute(CREATE_STOCKSNAPSHOT_QUERY)

class HistoryRepository:
    def __init__(self, connect: ConnectionFactory = connection):
        self._connect = connect

    def insert(self, params) -> None:
        with self._connect() as con:
            con.executemany(INSERT_HISTORY_QUERY, params)

    def get(self) -> list[history]:
        return _fetch_models(GET_HISTORY_QUERY, history, self._connect)

    def delete(self) -> None:
        _delete_table(DELETE_HISTORY_QUERY, self._connect)

class StockSnapshotRepository:
    def __init__(self, connect: ConnectionFactory = connection):
        self._connect = connect

    def insert(self, symbol: str, snapshot: StockSnapshot) -> None:
        values = {
            "symbol": symbol,
            "currency": snapshot.currency,
            "financial_currency": snapshot.financialCurrency,
            "prices": json.dumps([price.model_dump() for price in snapshot.prices]),
            "metrics": json.dumps(snapshot.metrics),
        }
        with self._connect() as con:
            con.execute(INSERT_STOCKSNAPSHOT_QUERY, values)

    def get(self, symbol: str) -> StockSnapshot | None:
        snapshots = _fetch_models(
            GET_STOCKSNAPSHOT_QUERY,
            StockSnapshot,
            self._connect,
            _decode_stock_snapshot_row,
            {"symbol": symbol},
        )
        return snapshots[0] if snapshots else None

    def delete(self, symbol: str) -> None:
        _delete_table(
            DELETE_STOCKSNAPSHOT_QUERY,
            self._connect,
            {"symbol": symbol},
        )

class RepositoryFactory:
    def __init__(self, connect=connection):
        self._connect = connect

    def history(self) -> HistoryRepository:
        return HistoryRepository(self._connect)

def insert_stocksnapshot():
    with connection() as con:
        pass

T = TypeVar("T", bound=BaseModel)

def _fetch_models(
    query: str,
    model_type: type[T],
    connect: ConnectionFactory,
    row_transform: Callable[[dict[str, object]], dict[str, object]] | None = None,
    params: dict[str, object] | None = None,
) -> list[T]:
    result: list[T] = []
    with connect() as con:
        cursor = con.execute(query, params or {})
        if cursor.description is None:
            raise sqlite3.ProgrammingError("The query did not return columns")
        columns = [column[0] for column in cursor.description]
        for raw in cursor:
            row = dict(zip(columns, raw))
            if row_transform is not None:
                row = row_transform(row)
            result.append(model_type.model_validate(row))
    return result


def _decode_stock_snapshot_row(row: dict[str, object]) -> dict[str, object]:
    for column in ("prices", "metrics"):
        value = row[column]
        if not isinstance(value, str):
            raise TypeError(f"Expected JSON text in the {column!r} column")
        row[column] = json.loads(value)
    return row


def _delete_table(
    delete_query: str,
    connect: ConnectionFactory,
    params: dict[str, object] | None = None,
) -> None:
    with connect() as con:
        con.execute(delete_query, params or {})
