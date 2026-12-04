import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager
from pydantic import BaseModel
from typing import TypeVar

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

CREATE_PRICE_TYPE_QUERY="""
    CREATE TYPE price_point AS (
        date TEXT not NULL,
        close float not NULL,
        volume float
    );
"""

CREATE_STOCKSNAPSHOT_QUERY="""
    CREATE TABLE IF NOT EXISTS stocksnapshot (
        currency TEXT not NULL,
        financial_currency TEXT,
        prices price_point[],
        metrics JSONB DEFAULT '{}'::jsonb
    );
"""

INSERT_STOCKSNAPSHOT_QUERY="""
    INSERT INTO stocksnapshot
        (currency, financial_currency, prices, metrics)
    VALUES
        (:currency, :financial_currency, :prices, :metrics);
"""

GET_STOCKSNAPSHOT_QUERY="""
    SELECT * FROM stocksnapshot;
"""

DELETE_STOCKSNAPSHOT_QUERY="""

"""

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

def create_table():
    with connection() as con:
        con.execute(CREATE_HISTORY_QUERY)

class HistoryRepository:
    def __init__(self, connect: ConnectionFactory = connection):
        self._connect = connect

    def insert(self, params) -> None:
        with self._connect() as con:
            con.executemany(INSERT_HISTORY_QUERY, params)

    def get(self):
        return _fetch_models(GET_HISTORY_QUERY, history, self._connect)

    def delete(self) -> None:
        _delete_table(DELETE_HISTORY_QUERY, self._connect)

class StockSnapshotRepository:
    def __init__(self, connect: ConnectionFactory = connection):
        self._connect = connect

    def insert(self, params) -> None:
        with self._connect() as con:
            con.execute(INSERT_STOCKSNAPSHOT_QUERY)

    def get(self):
        return _fetch_models(GET_STOCKSNAPSHOT_QUERY, StockSnapshot, self._connect)

    def delete(self):
        _delete_table(DELETE_STOCKSNAPSHOT_QUERY, self._connect)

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
) -> list[T]:
    result: list[T] = []
    with connect() as con:
        cursor = con.execute(query)
        columns = [column[0] for column in cursor.description]
        for raw in cursor:
            row = dict(zip(columns, raw))
            result.append(model_type.model_validate(row))
    return result

def _delete_table(
    delete_query: str,
    connect: ConnectionFactory,
) -> None:
    with connect() as con:
        con.execute(delete_query)
