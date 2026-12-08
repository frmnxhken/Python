import csv
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler

TRANSACTION_EVENTS = {"ORDER_SENT", "ORDER_FILLED", "ORDER_REJECTED", "ORDER_FAILED",
                      "POSITION_OPENED", "POSITION_CLOSED", "SIMULATED"}
DECISION_EVENTS = {"DECISION", "NO_TRADE", "SKIPPED"}


class TradeLogger:

    FIELDS = ["time", "event", "symbol", "direction", "volume", "price",
              "sl", "tp", "retcode", "ticket", "profit", "note"]

    def __init__(self, csv_name="transactions.csv", log_name="bot.log", console=True):
        folder = os.path.dirname(os.path.abspath(__file__))
        self.csv_path = os.path.join(folder, csv_name)
        self.console = console

        self.logger = logging.getLogger("bot")
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        if not self.logger.handlers:  # avoid duplicate lines if created twice
            handler = RotatingFileHandler(os.path.join(folder, log_name),
                                          maxBytes=1_000_000, backupCount=3,
                                          encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
            self.logger.addHandler(handler)

    @staticmethod
    def format_line(event, fields):
        symbol = fields.get("symbol", "")
        direction = fields.get("direction", "")
        note = fields.get("note", "")
        skip = {"symbol", "direction", "note"}
        details = " ".join(f"{k}={v}" for k, v in fields.items()
                           if k not in skip and v not in (None, ""))

        if event in TRANSACTION_EVENTS:
            tags = "[TRANSACTION]" + (f"[{direction}]" if direction else "") + f"[{symbol}]"
            value = event
        elif event in DECISION_EVENTS:
            tags = f"[DECISION][{symbol}]"
            value = direction if event == "DECISION" else f"{event} {direction}".strip()
        else:  # START, STOP, ...
            tags = f"[{event}][{symbol}]"
            value = ""

        value = " ".join(x for x in (value, details) if x)
        if note:
            value = f"{value} | {note}" if value else note
        return f"{tags} = {value}"

    def log(self, event, **fields):
        line = self.format_line(event, fields)
        self.logger.info(line)
        if self.console:
            print(line)

        row = {"time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "event": event}
        row.update(fields)
        try:
            is_new = not os.path.exists(self.csv_path)
            with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=self.FIELDS, extrasaction="ignore")
                if is_new:
                    writer.writeheader()
                writer.writerow(row)
        except OSError as e:
            print(f"Could not write the transaction log: {e}")