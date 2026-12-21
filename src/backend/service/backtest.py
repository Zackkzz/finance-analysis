import yfinance
import talib as ta
import numpy as np
import pandas as pd
from talib.abstract import *
from backtesting.lib import SignalStrategy, TrailingStrategy
from backtesting.test import SMA
from backtesting import Backtest

class test_strategy(SignalStrategy, TrailingStrategy):
    def init(self):
        super().init()

        # KDJ indicator
        k, d, j = self.I(
            KDJ,
            {
                "high": self.data.High,
                "low": self.data.Low,
                "close": self.data.Close,
            },
            name=("K", "D", "J"),
        )
        # MACD indicator
        macd, macdsignal, macdhist = self.I(
            MACD,
            {
                "close": self.data.Close,
            },
            name=("MACD"),
        )
        # RSI
        rsi = self.I(
            RSI,
            {
                "close": self.data.Close,
            },
            name=("RSI"),
        )
        # Bollinger Bands
        upper, middle, lower = self.I(
            BBANDS,
            {
                "close": self.data.Close,
            },
            color=("red", "orange", "green"),
            name=("upper, middle, lower"),
        )

        k = pd.Series(k)
        d = pd.Series(d)
        macd = pd.Series(macd)
        macdsignal = pd.Series(macdsignal)
        rsi = pd.Series(rsi)
        close = pd.Series(self.data.Close)
        middle = pd.Series(middle)
        upper = pd.Series(upper)
        lower = pd.Series(lower)

        k_cross_up = (k > d) & (k.shift(1) <= d.shift(1))
        b_cross_up = (close > lower) & (close.shift(1) <= lower.shift(1))
        entry_condition = (
            k_cross_up
            & (macd > macdsignal)
            & (rsi < 70)
            & (((upper > close) & (close > middle)) | (b_cross_up))
        )

        entry_size = entry_condition.astype(float) * 0.95
        self.set_signal(entry_size=entry_size.to_list())

        self.set_trailing_sl(2)

def run_strategy(symbol: str, period: str = '1y', interval: str = '1d', commission: float = .002):
    ticker = yfinance.Ticker(symbol)
    history = ticker.history(period=period, interval=interval)
    bt = Backtest(history, test_strategy, commission=commission)
    stats = bt.run()
    return stats