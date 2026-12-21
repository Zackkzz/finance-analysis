import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException, Response
from pydantic import ValidationError

from backend.model.schemas import ModelResponse
from backend.model.workflows import require_news_analysis
from backend.schemas import (
    AnalyzedNewsContent,
    GetIncomeStmtResult,
    NewsAnalysisResponse,
    NewsContent,
    StockNewsResponse,
    StockSnapshot,
)
from backend.service.db import create_table
from backend.service.financials import fetch_income_stmt
from backend.service.news import get_news
from backend.service.search import search
from backend.service.stocks.main import get_stock
from backend.service.backtest import run_strategy

PORT = 8000
logger = logging.getLogger(__name__)

# Create FastAPI lifespan
@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
    create_table()
    yield

# Create runtime process
app = FastAPI(lifespan=lifespan)


# ------------------------------ Post Requests ------------------------------ #
@app.post("/api/news/analysis", response_model=NewsAnalysisResponse)
async def get_news_analysis(
    symbol: str, news_content: list[NewsContent]
) -> NewsAnalysisResponse:
    if not news_content:
        return NewsAnalysisResponse(articles=[])

    result = await require_news_analysis(symbol, news_content)
    if result is None:
        logger.error("The analysis service returned no response for %s", symbol)
        raise HTTPException(
            status_code=502,
            detail="The analysis service returned no response.",
        )
    model_response, article_count = result
    try:
        response = ModelResponse.model_validate_json(model_response)
    except ValidationError as err:
        logger.exception(
            "The analysis service returned invalid JSON or schema for %s", symbol
        )
        raise HTTPException(
            status_code=502,
            detail="The analysis service returned an unexpected response.",
        ) from err
    analysis_by_id = {item.id: item.analysis for item in response.analyses}
    articles = [
        AnalyzedNewsContent.model_validate(
            {
                **article.model_dump(),
                "analysis": analysis_by_id.get(article.id),
            }
        )
        for article in news_content
    ]

    return NewsAnalysisResponse(
        articles=articles,
        summary=response.summary if article_count else None,
        summaryArticleCount=article_count,
    )

# ------------------------------ Post Requests above ------------------------------ #


# ------------------------------ Get Requests ------------------------------ #
@app.get("/")
def root():
    return {"Server is running": f"on port {PORT}"}


@app.get("/health/live", status_code=200, tags=["Health"])
async def health_check():
    """Confirms the FastAPI server process is running."""
    return {"status": "alive"}


@app.get("/v1/api/search")
def get_search(input: str, limit: int = 10, type: str | None = None):
    try:
        return search(input, limit, type)
    except ValueError as err:
        raise HTTPException(
            status_code=422, detail="The given `type` query is incorrect."
        ) from err


@app.get("/v1/api/stock", response_model=StockSnapshot)
def read_stocks(response: Response, symbol: str = "WTC.AX") -> StockSnapshot:
    """Return Yahoo Finance prices and metrics for the requested stock."""
    return get_stock(symbol)


@app.get("/v1/api/news")
async def read_news(symbol: str, count: int = 10):
    try:
        news_content = get_news(symbol, count)
    except ValidationError as err:
        raise HTTPException(
            status_code=502,
            detail="The news provider returned an unexpected response.",
        ) from err

    articles = [
        NewsContent.model_validate(
            {
                **article.model_dump(),
            }
        )
        for article in news_content
    ]

    return StockNewsResponse(
        symbol=symbol,
        articles=articles,
    )

@app.get("/v1/api/income-stmt")
async def get_income_stmt(symbol: str, freq: str = 'yearly') -> GetIncomeStmtResult:
    try:
        result = fetch_income_stmt(symbol, freq=freq)
    except ValidationError as err:
        raise HTTPException(
            status_code=502,
            detail="The financial provider returned an unexpected response."
        ) from err
    return result

@app.get("/v1/api/history-data")
async def get_history_data(symbol: str):
    pass

@app.get("/v1/api/backtest")
async def get_backtest(symbol: str, period: str = '1y', interval: str = '1d', commission: float = .002):
    stats = run_strategy(symbol, period, interval, commission)
    return Response(content=stats.to_json(), media_type="application/json")
# ------------------------------ Get Requests above ------------------------------ #

# ------------------------------ Run time ------------------------------ #
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    uvicorn.run(app, host="127.0.0.1", port=PORT)


def dev() -> None:
    uvicorn.run(
        "backend.route.api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    main()
