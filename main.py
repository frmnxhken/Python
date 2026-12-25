# Copyright 2026, MetaQuotes Ltd.
# https://www.mql5.com

import os
import time

import MetaTrader5 as mt5
from Indicators import BoulingerBands, RSI, ParabolicSAR
from Logger import TradeLogger
from research.config import TERMINAL_PATH

# ---------------- CONFIG ----------------
# Credentials and the terminal path come from .env (loaded by research.config).
ENABLE_TRADING = True  # False = only print signals, True = send real orders
MAGIC = 123456

# Signal window: seconds left before the H1 candle closes (3 to 2 minutes)
WINDOW_MAX = 180
WINDOW_MIN = 120
# Skip the entry if the new candle opened more than this many seconds ago
MAX_ENTRY_DELAY = 60

M15, M30, H1, D1, W1 = (mt5.TIMEFRAME_M15, mt5.TIMEFRAME_M30, mt5.TIMEFRAME_H1,
                        mt5.TIMEFRAME_D1, mt5.TIMEFRAME_W1)
H1_SECONDS = 3600
TF_NAMES = {M15: "M15", M30: "M30", H1: "H1", D1: "D1", W1: "W1"}

MIN_CONFIRMS = 2       # how many of M30 / D1 / W1 must confirm (0 = turn them off)

# RSI: absolute signal, no other confirmation needed
RSI_TIMEFRAMES = (H1, M15)  # timeframes the RSI is read on (each one can trigger)
RSI_PERIOD = 14
RSI_OVERBOUGHT = 70    # at/above this -> SELL advice
RSI_OVERSOLD = 30      # at/below this -> BUY advice
RSI_CANDLES = 200      # candles fetched so the RSI matches the chart

# Price levels that confirm the RSI signal:
#   up level   = average high of the last LEVEL_CANDLES closed candles
#   down level = average low  of the last LEVEL_CANDLES closed candles
# BUY only at/below the down level, SELL only at/above the up level.
LEVEL_TIMEFRAME = M15
LEVEL_CANDLES = 20     # closed candles used for the averages

# Parabolic SAR: supports the Bollinger signals (market saturation / trend side)
USE_SAR_FILTER = True  # False = ignore the SAR
SAR_TIMEFRAME = H1
SAR_STEP = 0.02
SAR_MAX = 0.2
SAR_CANDLES = 200


class Bot(BoulingerBands):
    def __init__(self, symbol, max_lot, min_lot, sl, tp, login=0, password="",
                 server="", magic=MAGIC, period=20, deviation=2.0):
        super().__init__(period, deviation)  # sets self.period and self.deviation

        self.account_info = None
        self.symbol = symbol
        self.max_lot = max_lot
        self.min_lot = min_lot
        self.stop_loss = sl      # distance in price units (e.g. 10 = 10.00 USD)
        self.take_profit = tp    # distance in price units
        self.magic = magic
        self.breaker = False

        self.account_id = login
        self.account_password = password
        self.server = server

        self.last_signal_candle = None  # H1 candle that already produced a signal
        self.pending = None             # (direction, candle_id) waiting for next open
        self.logger = TradeLogger()     # transactions.csv + bot.log
        self.known_positions = {}       # ticket -> position, to detect opens/closes
        self.setup_info = {}            # values of the last H1 setup that matched
        self.logged_rejects = set()     # (candle_id, direction) already logged as NO_TRADE
        self.rsi = RSI(RSI_PERIOD, RSI_OVERBOUGHT, RSI_OVERSOLD)
        self.last_rsi_candle = {tf: None for tf in RSI_TIMEFRAMES}  # RSI acts once per candle, per timeframe
        self.last_level_log = {tf: None for tf in RSI_TIMEFRAMES}   # level-reject logged once per candle
        self.sar = ParabolicSAR(SAR_STEP, SAR_MAX)

    # ---------- connection ----------
    def connect(self):
        if not mt5.initialize(path=TERMINAL_PATH):
            print(f"Cannot connect to the MetaTrader 5 terminal, Reason: {mt5.last_error()}")
            return False
        print(f"Connection established, MetaTrader 5 Version {mt5.version()}")
        return True

    def login(self):
        # initialize() must succeed before this is called
        if not self.account_id:
            self.account_info = mt5.account_info()
            if self.account_info is None:
                print("No login given and the terminal is not logged in")
                return False
            print("Using the account already logged in on the terminal")
            return True

        if mt5.login(login=self.account_id, password=self.account_password,
                     server=self.server):
            self.account_info = mt5.account_info()
            print("Successfully logged in")
            return True

        print(f"Failed to log in to the account, reason: {mt5.last_error()}")
        return False

    def shutdown(self):
        self.logger.log("STOP", symbol=self.symbol)
        mt5.shutdown()
        print("Bot successfully stopped!")

    # ---------- data ----------
    def get_rates(self, time_frame, count, symbol=None, start_pos=0):
        symbol = symbol or self.symbol
        rates = mt5.copy_rates_from_pos(symbol, time_frame, start_pos, count)

        if rates is None or len(rates) < count:
            print(f"No rates for timeframe {time_frame}: {mt5.last_error()}")
            return None

        return rates

    # ---------- the previous candles: trend + side of the middle line ----------
    def prior_trend(self, time_frame, direction, lookback=5, min_steps=3,
                    allowed_touches=0, start_pos=2):
        """
        Looks at the `lookback` candles BEFORE the signal candle
        (start_pos=2 skips the running candle and the signal candle).
        BUY : closes and lows rising, highs stay BELOW the middle line
        SELL: closes and highs falling, lows stay ABOVE the middle line
        """
        rates = self.get_rates(time_frame, self.period + lookback, start_pos=start_pos)
        if rates is None:
            return False
        closes, highs, lows = rates["close"], rates["high"], rates["low"]
        n = len(rates)

        if self.count_touches(closes, highs, lows, direction, lookback) > allowed_touches:
            return False

        steps = range(n - lookback + 1, n)
        if direction == "BUY":
            a = sum(closes[i] > closes[i - 1] for i in steps)
            b = sum(lows[i] > lows[i - 1] for i in steps)
        else:
            a = sum(closes[i] < closes[i - 1] for i in steps)
            b = sum(highs[i] < highs[i - 1] for i in steps)
        return a >= min_steps and b >= min_steps

    # ---------- H1 main trigger ----------
    def h1_setup(self, direction, ratio_target=0.25, ratio_tol=0.10, min_fill=0.25):
        """
        Signal candle = last CLOSED H1 candle.
        BUY : green, ~1/4 of its body BELOW the middle line
        SELL: red,   ~1/4 of its body ABOVE the middle line
        Running candle, 3-2 minutes before close: moving in the trade direction
        and already moved at least `min_fill` x the signal candle's body.
        """
        rates = self.get_rates(H1, self.period + 2, start_pos=0)
        if rates is None:
            return False
        closes = rates["close"]
        forming, signal = rates[-1], rates[-2]

        # 1) time window
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return False
        seconds_left = forming["time"] + H1_SECONDS - tick.time
        if not (WINDOW_MIN < seconds_left <= WINDOW_MAX):
            return False

        # 2) signal candle shape against the middle line (closed candles only)
        lower, mid, upper = self.bands(closes, end=len(closes) - 1)
        o, c = signal["open"], signal["close"]
        if direction == "BUY":
            if c <= o:
                return False
            ratio = self.body_share(o, c, mid, "below")
        else:
            if c >= o:
                return False
            ratio = self.body_share(o, c, mid, "above")
        if ratio is None or abs(ratio - ratio_target) > ratio_tol:
            return False

        # 3) running candle goes in the trade direction and is "filled" enough
        body = abs(c - o)
        move = tick.bid - forming["open"]
        if direction == "BUY":
            if move <= 0 or move < min_fill * body:
                return False
        else:
            if move >= 0 or -move < min_fill * body:
                return False

        print(f"H1 {direction} setup: lower={lower:.2f} mid={mid:.2f} upper={upper:.2f} "
              f"ratio={ratio:.2f} move={move:+.2f} left={seconds_left}s")
        self.setup_info = {"lower": lower, "mid": mid, "upper": upper, "ratio": ratio,
                           "move": move, "seconds_left": seconds_left, "bid": tick.bid}
        return int(forming["time"])  # candle id

    # ---------- confirmation: ~1/8 of body on the "wrong" side of the middle ----------
    def body_ratio_confirms(self, time_frame, direction, target=0.125, tol=0.05,
                            start_pos=1):
        # start_pos=1: the last CLOSED candle is rates[-1]
        rates = self.get_rates(time_frame, self.period, start_pos=start_pos)
        if rates is None:
            return False

        mid = self.middle(rates["close"])
        o, c = rates[-1]["open"], rates[-1]["close"]
        if direction == "BUY":
            if c <= o:
                return False
            side = self.body_share(o, c, mid, "below")   # 1/8 BELOW the middle
        else:
            if c >= o:
                return False
            side = self.body_share(o, c, mid, "above")   # 1/8 ABOVE the middle
        return side is not None and abs(side - target) <= tol

    def tf_confirms(self, time_frame, direction, lookback=5, min_steps=3):
        shape_ok = self.body_ratio_confirms(time_frame, direction)
        prior_ok = self.prior_trend(time_frame, direction,
                                    lookback=lookback, min_steps=min_steps)
        return shape_ok and prior_ok, shape_ok, prior_ok

    # ---------- decision (runs only inside the 3-2 minute window) ----------
    def no_trade(self, key, direction, reason):
        self.logged_rejects.add(key)  # log each rejected setup only once
        self.logger.log("NO_TRADE", symbol=self.symbol, direction=direction, note=reason)

    def check_signal(self, min_confirms=MIN_CONFIRMS):
        for direction in ("BUY", "SELL"):
            candle_id = self.h1_setup(direction)
            if not candle_id or candle_id == self.last_signal_candle:
                continue
            key = (candle_id, direction)
            if key in self.logged_rejects:
                continue  # already decided "no trade" for this candle

            info = self.setup_info
            h1_text = (f"H1 body ratio={info['ratio']:.2f}, running candle move="
                       f"{info['move']:+.2f}, middle={info['mid']:.2f}, "
                       f"{info['seconds_left']}s left")

            if not self.prior_trend(H1, direction):
                self.no_trade(key, direction, f"{h1_text}; previous 5 H1 candles do not fit")
                continue

            # SAR must agree: dots below price for BUY, above price for SELL
            sar_text = "SAR filter off"
            if USE_SAR_FILTER:
                sar = self.sar_state()
                if sar is None:
                    continue  # no data yet, try again on the next loop
                sar_text = (f"SAR={sar['value']:.2f} ({'below' if sar['trend'] == 'BUY' else 'above'} price, "
                            f"{sar['bars_since_flip']} candles since flip)")
                if sar["trend"] != direction:
                    self.no_trade(key, direction,
                                  f"{h1_text}; previous 5 H1 candles fit; {sar_text}, "
                                  f"does not support {direction}")
                    continue

            # M30, D1, W1 only confirm (set min_confirms=0 to turn them off)
            results, details = {}, []
            for name, tf in (("M30", M30), ("D1", D1), ("W1", W1)):
                ok, shape_ok, prior_ok = self.tf_confirms(tf, direction)
                results[name] = ok
                details.append(f"{name}(shape={shape_ok}, prior={prior_ok})")
                print(f"{name}: shape={shape_ok} prior={prior_ok} -> {ok}")

            score = sum(results.values())
            conf_text = f"confirmations {score}/3 (need {min_confirms}): " + ", ".join(details)
            print(f"{direction} confirmations {score}/3")

            if score < min_confirms:
                self.no_trade(key, direction,
                              f"{h1_text}; previous 5 H1 candles fit; {sar_text}; {conf_text}")
                continue

            # all conditions met: lock the decision
            self.last_signal_candle = candle_id
            self.pending = (direction, candle_id)
            self.logger.log("DECISION", symbol=self.symbol, direction=direction,
                            price=info["bid"],
                            note=f"all conditions met | {h1_text}; previous 5 H1 candles fit; "
                                 f"{sar_text}; {conf_text} | entry at next H1 open")
            return direction
        return None

    # ---------- SAR: supports the Bollinger signals ----------
    def sar_state(self, time_frame=SAR_TIMEFRAME):
        rates = self.get_rates(time_frame, SAR_CANDLES, start_pos=0)
        if rates is None:
            return None
        return self.sar.state(rates["high"], rates["low"])

    # ---------- average high / low levels (last N closed candles) ----------
    def avg_levels(self):
        """Returns (down_level, up_level) = (average low, average high) of the last
        LEVEL_CANDLES closed candles on LEVEL_TIMEFRAME, or None."""
        rates = self.get_rates(LEVEL_TIMEFRAME, LEVEL_CANDLES + 2, start_pos=0)
        if rates is None:
            return None
        window = rates[-(LEVEL_CANDLES + 1):-1]  # closed bars only, skip the forming one
        return float(window["low"].mean()), float(window["high"].mean())

    # ---------- RSI: absolute signal, immediate entry (H1 and M15) ----------
    def check_rsi(self):
        levels = self.avg_levels()
        tick = mt5.symbol_info_tick(self.symbol)
        if levels is None or tick is None:
            return False
        down_level, up_level = levels  # down = average low, up = average high

        chosen = None  # (timeframe, direction, value) that passed both RSI and the levels
        for timeframe in RSI_TIMEFRAMES:
            rates = self.get_rates(timeframe, RSI_CANDLES, start_pos=0)
            if rates is None:
                continue

            value = self.rsi.calculate(rates["close"])  # last close = current price
            direction = self.rsi.signal(value)
            candle_id = int(rates[-1]["time"])
            if direction is None or candle_id == self.last_rsi_candle[timeframe]:
                continue

            # level confirmation: BUY only at/below average low, SELL only at/above average high
            price = tick.ask if direction == "BUY" else tick.bid
            if direction == "BUY" and price > down_level:
                self.log_level_reject(timeframe, direction, value, price, candle_id,
                                      down_level, up_level)
                continue
            if direction == "SELL" and price < up_level:
                self.log_level_reject(timeframe, direction, value, price, candle_id,
                                      down_level, up_level)
                continue

            self.last_rsi_candle[timeframe] = candle_id  # act once per candle, per timeframe
            if chosen is None:
                chosen = (timeframe, direction, value, price)

        if chosen is None:
            return False

        timeframe, direction, value, price = chosen
        limit = RSI_OVERSOLD if direction == "BUY" else RSI_OVERBOUGHT
        side = "at/below" if direction == "BUY" else "at/above"
        tf_name = TF_NAMES.get(timeframe, str(timeframe))
        level_tf = TF_NAMES.get(LEVEL_TIMEFRAME, str(LEVEL_TIMEFRAME))
        level = down_level if direction == "BUY" else up_level
        self.logger.log("DECISION", symbol=self.symbol, direction=direction,
                        note=f"{tf_name} RSI({RSI_PERIOD})={value:.1f} is {side} {limit} | "
                             f"price {price:.2f} is beyond the {level_tf} "
                             f"{'down' if direction == 'BUY' else 'up'} level {level:.2f} | "
                             f"entering immediately, no other confirmation")
        self.enter(direction)
        return True

    def log_level_reject(self, timeframe, direction, value, price, candle_id,
                         down_level, up_level):
        """Log a level rejection once per candle and timeframe."""
        if candle_id == self.last_level_log[timeframe]:
            return
        self.last_level_log[timeframe] = candle_id
        level = down_level if direction == "BUY" else up_level
        side = "above" if direction == "BUY" else "below"
        tf_name = TF_NAMES.get(timeframe, str(timeframe))
        self.logger.log("NO_TRADE", symbol=self.symbol, direction=direction,
                        note=f"{tf_name} RSI({RSI_PERIOD})={value:.1f} fired but price "
                             f"{price:.2f} is {side} the "
                             f"{'down' if direction == 'BUY' else 'up'} level {level:.2f}")

    def enter(self, direction):
        """Send the order, or only log it while ENABLE_TRADING is False."""
        if ENABLE_TRADING:
            self.place_order(direction)
            return
        tick = mt5.symbol_info_tick(self.symbol)
        self.logger.log("SIMULATED", symbol=self.symbol, direction=direction,
                        price=(tick.ask if direction == "BUY" else tick.bid) if tick else None,
                        note="ENABLE_TRADING is False, no order sent")

    # ---------- entry at the open of the next candle ----------
    def execute_pending(self):
        if not self.pending:
            return
        direction, candle_id = self.pending
        rates = self.get_rates(H1, 1, start_pos=0)
        if rates is None:
            return
        current_id = int(rates[0]["time"])
        if current_id == candle_id:
            return  # the signal candle is still running, keep waiting

        self.pending = None
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return
        delay = tick.time - current_id
        if delay > MAX_ENTRY_DELAY:
            self.logger.log("SKIPPED", symbol=self.symbol, direction=direction,
                            note=f"new candle opened {delay}s ago")
            return

        print(f"New H1 candle opened, entering {direction}")
        self.enter(direction)

    # ---------- orders ----------
    def has_open_position(self):
        positions = mt5.positions_get(symbol=self.symbol)
        return any(p.magic == self.magic for p in (positions or []))

    def place_order(self, direction):
        if self.has_open_position():
            self.logger.log("SKIPPED", symbol=self.symbol, direction=direction,
                            note="already have an open position")
            return None

        info = mt5.symbol_info(self.symbol)
        tick = mt5.symbol_info_tick(self.symbol)
        if info is None or tick is None:
            self.logger.log("ORDER_FAILED", symbol=self.symbol, direction=direction,
                            note=f"no symbol/tick data {mt5.last_error()}")
            return None

        digits = info.digits
        if direction == "BUY":
            order_type, price = mt5.ORDER_TYPE_BUY, tick.ask
            sl, tp = price - self.stop_loss, price + self.take_profit
        else:
            order_type, price = mt5.ORDER_TYPE_SELL, tick.bid
            sl, tp = price + self.stop_loss, price - self.take_profit

        request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": self.symbol,
            "volume": self.min_lot,
            "type": order_type,
            "price": price,
            "sl": round(sl, digits),
            "tp": round(tp, digits),
            "deviation": 20,
            "magic": self.magic,
            "comment": "bb-bot",
            "type_time": mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,  # change if error 10030
        }
        self.logger.log("ORDER_SENT", symbol=self.symbol, direction=direction,
                        volume=self.min_lot, price=price, sl=request["sl"],
                        tp=request["tp"])
        result = mt5.order_send(request)
        if result is None:
            self.logger.log("ORDER_FAILED", symbol=self.symbol, direction=direction,
                            note=f"order_send returned None {mt5.last_error()}")
        elif result.retcode != mt5.TRADE_RETCODE_DONE:
            self.logger.log("ORDER_REJECTED", symbol=self.symbol, direction=direction,
                            retcode=result.retcode, note=result.comment)
        else:
            self.logger.log("ORDER_FILLED", symbol=self.symbol, direction=direction,
                            volume=result.volume, price=result.price,
                            retcode=result.retcode, ticket=result.order,
                            note=f"requested {price}, slippage {result.price - price:+.2f}")
        return result

    # ---------- log positions that opened or closed ----------
    def check_positions(self):
        positions = mt5.positions_get(symbol=self.symbol)
        if positions is None:  # error, do not guess
            return
        current = {p.ticket: p for p in positions if p.magic == self.magic}

        for ticket, p in current.items():
            if ticket not in self.known_positions:
                self.logger.log("POSITION_OPENED", symbol=p.symbol,
                                direction="BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL",
                                volume=p.volume, price=p.price_open, sl=p.sl, tp=p.tp,
                                ticket=ticket)

        reasons = {mt5.DEAL_REASON_SL: "stop loss", mt5.DEAL_REASON_TP: "take profit",
                   mt5.DEAL_REASON_CLIENT: "closed manually",
                   mt5.DEAL_REASON_EXPERT: "closed by a program"}
        for ticket, p in self.known_positions.items():
            if ticket in current:
                continue
            direction = "BUY" if p.type == mt5.POSITION_TYPE_BUY else "SELL"
            deals = mt5.history_deals_get(position=ticket) or []
            exits = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT]
            if exits:
                d = exits[-1]
                self.logger.log("POSITION_CLOSED", symbol=d.symbol, direction=direction,
                                volume=d.volume,
                                price=d.price, ticket=ticket,
                                profit=round(d.profit + d.commission + d.swap, 2),
                                note=reasons.get(d.reason, f"reason code {d.reason}"))
            else:
                self.logger.log("POSITION_CLOSED", symbol=p.symbol, direction=direction,
                                ticket=ticket,
                                note="closed, deal details not found")

        self.known_positions = current

    # ---------- heartbeat so you can see the bot is alive ----------
    def status(self):
        rates = self.get_rates(H1, 1, start_pos=0)
        tick = mt5.symbol_info_tick(self.symbol)
        if rates is None or tick is None:
            return
        left = int(rates[0]["time"]) + H1_SECONDS - tick.time
        if self.pending:
            state = "signal locked, waiting for the next H1 open"
        elif WINDOW_MIN < left <= WINDOW_MAX:
            state = "inside the signal window"
        elif left > WINDOW_MAX:
            state = f"window opens in {left - WINDOW_MAX}s"
        else:
            state = "window passed, waiting for the next candle"
        print(f"[{self.symbol}] bid={tick.bid:.2f} | {left}s left in H1 candle | {state}")

    # ---------- welcome screen ----------
    def welcome(self):
        line, thin = "=" * 66, "-" * 66
        tf = lambda t: TF_NAMES.get(t, str(t))
        mode = ("LIVE ORDERS (ENABLE_TRADING = True)" if ENABLE_TRADING
                else "SIMULATION, no orders are sent (ENABLE_TRADING = False)")
        account = self.account_id if self.account_id else "the account already logged in on the terminal"

        print(line)
        print("  METATRADER 5 TRADING BOT")
        print(line)
        print(f"  Mode         : {mode}")
        print(f"  Symbol       : {self.symbol}")
        print(f"  Account      : {account}")
        print(f"  Lot          : min {self.min_lot} | max {self.max_lot} (orders use {self.min_lot})")
        print(f"  Stop loss    : {self.stop_loss} (price distance)")
        print(f"  Take profit  : {self.take_profit} (price distance)")
        print(f"  Magic number : {self.magic}")
        print(thin)
        print("  INDICATORS")
        print(f"  Bollinger Bands : period {self.period}, deviation {self.deviation}, middle line = SMA")
        print(f"                    main {tf(H1)}, confirmations {tf(M30)} / {tf(D1)} / {tf(W1)} "
              f"(need {MIN_CONFIRMS} of 3)")
        print(f"  Parabolic SAR   : step {self.sar.step}, max {self.sar.maximum}, {tf(SAR_TIMEFRAME)}, "
              f"{'required filter for Bollinger signals' if USE_SAR_FILTER else 'OFF'}")
        rsi_tfs = " / ".join(tf(t) for t in RSI_TIMEFRAMES)
        print(f"  RSI             : period {self.rsi.period}, {rsi_tfs}, "
              f"BUY at/below {self.rsi.oversold}, SELL at/above {self.rsi.overbought}")
        print(f"                    confirmed by {tf(LEVEL_TIMEFRAME)} price levels: "
              f"BUY at/below average low, SELL at/above average high "
              f"({LEVEL_CANDLES} closed bars)")
        print(thin)
        print("  RULES")
        print(f"  Bollinger signal : evaluated {WINDOW_MIN}-{WINDOW_MAX}s before the {tf(H1)} candle closes,")
        print(f"                     entry at the next {tf(H1)} open (skipped if more than {MAX_ENTRY_DELAY}s late)")
        print("  One position at a time per magic number")
        print("  Log files        : transactions.csv, bot.log")
        print(line)
        print("  Press Ctrl+C to stop")
        print(line)

    # ---------- main loop ----------
    def main(self):
        self.welcome()
        # 1) connect first, 2) log in second (login fails with -10004 otherwise)
        if not self.connect():
            return
        if not self.login():
            self.shutdown()
            return
        self.logger.log("START", symbol=self.symbol,
                        note=f"trading {'ON' if ENABLE_TRADING else 'OFF'}")

        try:
            if not mt5.symbol_select(self.symbol, True):
                print(f"Failed to select {self.symbol}")
                return

            last_status = 0
            while not self.breaker:
                self.check_rsi()  # absolute signal, checked first on every loop

                if self.pending:
                    self.execute_pending()
                else:
                    self.check_signal()

                self.check_positions()

                if time.time() - last_status >= 30:  # print a status line every 30s
                    self.status()
                    last_status = time.time()

                time.sleep(0.8)
        except KeyboardInterrupt:
            print("Stopped by user")
        except Exception as e:
            print(f"Error occurred: {e} | MT5: {mt5.last_error()}")
        finally:
            self.shutdown()


if __name__ == "__main__":
    bot = Bot(
        "XAUUSD",
        0.3,
        0.1,
        10,
        30,
        # credentials come from environment variables, not from the code
        login=int(os.environ.get("MT5_LOGIN", "0")),
        password=os.environ.get("MT5_PASSWORD", ""),
        server=os.environ.get("MT5_SERVER", ""),
    )

    bot.main()