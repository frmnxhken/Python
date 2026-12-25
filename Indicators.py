import numpy as np


class BoulingerBands:
    """
    Bollinger Bands: pure calculation, no MT5 calls.
    Defaults match MT5: period 20, deviation 2, SMA of the close.
    `closes`, `highs` and `lows` are numpy arrays (oldest first).
    """

    def __init__(self, period=20, deviation=2.0):
        self.period = period
        self.deviation = deviation

    def sma(self, closes, end=None):
        """Simple moving average of the `period` closes that finish at index end-1.
        Example: the SMA as it was 3 candles ago = sma(closes, end=len(closes) - 3)."""
        end = len(closes) if end is None else end
        return closes[end - self.period:end].mean()

    def middle(self, closes, end=None):
        """Middle line of the Bollinger Bands (it is the SMA)."""
        return self.sma(closes, end)

    def bands(self, closes, end=None):
        """Returns (lower, middle, upper)."""
        end = len(closes) if end is None else end
        window = closes[end - self.period:end]
        mid = self.sma(closes, end)
        std = window.std()  # population std, same as MT5's iBands
        return mid - self.deviation * std, mid, mid + self.deviation * std

    @staticmethod
    def body_share(o, c, mid, side):
        """
        Share (0 to 1) of the candle body that lies "above" or "below" the
        middle line. Returns None if the middle line does not cut the body.
        """
        body = abs(c - o)
        low, high = min(o, c), max(o, c)
        if body == 0 or not (low < mid < high):
            return None
        if side == "above":
            return (high - mid) / body
        return (mid - low) / body

    def count_touches(self, closes, highs, lows, direction, lookback):
        """
        Counts how many of the last `lookback` candles reached the middle line.
        BUY : a candle touches if its high >= its middle line
        SELL: a candle touches if its low  <= its middle line
        `closes` must hold at least period + lookback candles.
        """
        n = len(closes)
        touches = 0
        for i in range(n - lookback, n):
            mid_i = self.middle(closes, end=i + 1)  # middle line at candle i
            if direction == "BUY" and highs[i] >= mid_i:
                touches += 1
            if direction == "SELL" and lows[i] <= mid_i:
                touches += 1
        return touches


class RSI:
    """
    Relative Strength Index with Wilder's smoothing (same method as MT5's iRSI).
    Pure calculation, no MT5 calls.
    At/above `overbought` -> "SELL", at/below `oversold` -> "BUY".
    """

    def __init__(self, period=14, overbought=70, oversold=30):
        self.period = period
        self.overbought = overbought
        self.oversold = oversold

    def calculate(self, closes):
        """RSI of the last close. Give it plenty of candles (150+) so the
        smoothing settles and the value matches the chart."""
        closes = np.asarray(closes, dtype=float)
        if len(closes) <= self.period:
            raise ValueError("not enough candles for the RSI")

        deltas = np.diff(closes)
        gains = np.where(deltas > 0, deltas, 0.0)
        losses = np.where(deltas < 0, -deltas, 0.0)

        avg_gain = gains[:self.period].mean()
        avg_loss = losses[:self.period].mean()
        for i in range(self.period, len(deltas)):
            avg_gain = (avg_gain * (self.period - 1) + gains[i]) / self.period
            avg_loss = (avg_loss * (self.period - 1) + losses[i]) / self.period

        if avg_loss == 0:
            return 100.0 if avg_gain > 0 else 50.0
        rs = avg_gain / avg_loss
        return 100.0 - 100.0 / (1.0 + rs)

    def signal(self, value):
        """"BUY" if RSI is at/below oversold, "SELL" if at/above overbought, else None."""
        if value <= self.oversold:
            return "BUY"
        if value >= self.overbought:
            return "SELL"
        return None


class ParabolicSAR:
    """
    Parabolic SAR (Wilder), defaults match MT5: step 0.02, maximum 0.2.
    Pure calculation, no MT5 calls. Give it plenty of candles (150+) so the
    start-up guess settles and the dots match the chart.
    Dots below price = uptrend ("BUY"), dots above price = downtrend ("SELL").
    """

    def __init__(self, step=0.02, maximum=0.2):
        self.step = step
        self.maximum = maximum

    def calculate(self, highs, lows):
        """Returns (sar_values, is_long), one item per candle."""
        highs = np.asarray(highs, dtype=float)
        lows = np.asarray(lows, dtype=float)
        n = len(highs)
        if n < 3:
            raise ValueError("not enough candles for the SAR")

        sar = np.zeros(n)
        is_long = np.zeros(n, dtype=bool)

        long = True                      # start-up guess, corrects itself after a flip
        af = self.step
        ep = highs[0]
        sar[0], is_long[0] = lows[0], True

        for i in range(1, n):
            new_sar = sar[i - 1] + af * (ep - sar[i - 1])
            prev2 = i - 2 if i >= 2 else i - 1
            if long:
                new_sar = min(new_sar, lows[i - 1], lows[prev2])
                if lows[i] < new_sar:    # price crossed the dot: flip to downtrend
                    long = False
                    new_sar = ep
                    ep = lows[i]
                    af = self.step
                elif highs[i] > ep:
                    ep = highs[i]
                    af = min(af + self.step, self.maximum)
            else:
                new_sar = max(new_sar, highs[i - 1], highs[prev2])
                if highs[i] > new_sar:   # price crossed the dot: flip to uptrend
                    long = True
                    new_sar = ep
                    ep = highs[i]
                    af = self.step
                elif lows[i] < ep:
                    ep = lows[i]
                    af = min(af + self.step, self.maximum)
            sar[i], is_long[i] = new_sar, long
        return sar, is_long

    def state(self, highs, lows):
        """Latest SAR: value, trend ("BUY"/"SELL") and candles since the last flip."""
        sar, is_long = self.calculate(highs, lows)
        bars = 0
        for i in range(len(is_long) - 1, 0, -1):
            if is_long[i] != is_long[i - 1]:
                break
            bars += 1
        return {"value": float(sar[-1]),
                "trend": "BUY" if is_long[-1] else "SELL",
                "bars_since_flip": bars}