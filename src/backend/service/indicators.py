import yfinance as yf
import pandas_ta_classic as ta
import pandas as pd

from backend.service.stocks.main import get_history

CUSTOM_STRATEGY_A = ta.Strategy(
    name="custom_A",
    description="SMA 20,50, RSI and MACD",
    ta=[
        {"kind": "sma", "length": 50},
        {"kind": "sma", "length": 200},
        {"kind": "rsi"},
        {"kind": "macd", "fast": 8, "slow": 21},
    ]
)

def macd(symbol: str):
    ticker = yf.Ticker(ticker=symbol)
    data = ticker.history(period="60d", interval="1h")
    # Calculate the 12-period EMA
    data['EMA12'] = data['Close'].ewm(span=12, adjust=False).mean()

    # Calculate the 26-period EMA
    data['EMA26'] = data['Close'].ewm(span=26, adjust=False).mean()

    # Calculate MACD (the difference between 12-period EMA and 26-period EMA)
    data['MACD'] = data['EMA12'] - data['EMA26']

    # Calculate the 9-period EMA of MACD (Signal Line)
    data['Signal_Line'] = data['MACD'].ewm(span=9, adjust=False).mean()

def get_custom_strategy_A():
    history = get_history()
    df = pd.DataFrame(history)
    df.rename(columns={"open_price": "Open", "high_price": "High", "low_price": "Low", "close_price": "Close", "volume": "Volume"})
    df.ta.strategy(CUSTOM_STRATEGY_A)
    df.drop(columns=['Close', 'High', 'Low', 'Open', 'Volume'])
    records = df.to_dict(orient="records")
    return records