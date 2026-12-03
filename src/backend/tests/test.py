
from backend.service.financials import fetch_income_stmt
from backend.service.schemas import GetIncomeStmtResult

SYMBOL = "WTC.AX"


class TestFinancial:
    def test_get_income_stmt(self):
        result = fetch_income_stmt(SYMBOL)
        assert GetIncomeStmtResult.model_validate(result)
