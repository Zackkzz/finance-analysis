import yfinance as yf

from backend.db.pool import connection
from backend.db.schemas import history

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

INSERT_QUERY="""
    INSERT INTO history
        (date_time, open_price, high_price, low_price, close_price, volume, dividends, stock_splits)
    VALUES
        (:date_time, :open_price, :high_price, :low_price, :close_price, :volume, :dividends, :stock_splits);
"""

GET_QUERY="""
    SELECT * FROM history;
"""

DELETE_HISTORY_QUERY="""DELETE FROM history;"""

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

    insert_history(records)

def create_table():
    with connection() as con:
        con.execute(CREATE_HISTORY_QUERY)

def insert_history(params):
    with connection() as con:
        con.executemany(INSERT_QUERY, params)

def delete_history():
    with connection() as con:
        con.execute(DELETE_HISTORY_QUERY)

def get_history():
    result = []
    with connection() as con:
        cursor = con.execute(GET_QUERY)
        columns = [column[0] for column in cursor.description]
        print(columns)
        for raw in cursor:
            row = dict(zip(columns, raw))
            result.append(history.model_validate(row))
    return result
