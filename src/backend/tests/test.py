import sqlite3
from contextlib import contextmanager

from backend.service.financials import fetch_income_stmt
from backend.service.stocks.main import add_history
from backend.service.indicators import get_custom_strategy_A

from backend.schemas import GetIncomeStmtResult
from backend.service.db import (
    StockSnapshotRepository,
    create_table,
)

SYMBOL = "WTC.AX"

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

class TestFinancial:
    def test_get_income_stmt(self):
        result = fetch_income_stmt(SYMBOL)
        assert GetIncomeStmtResult.model_validate(result)

class TestIndicators:
    def test_get_custom_strategy(self, tmp_path):
        connect = _connection_factory(tmp_path / "test.db")
        create_table(connect)
        
        result = get_custom_strategy_A()