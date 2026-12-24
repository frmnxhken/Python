"""Bot-open labels shared by the PC watcher and WhatsApp reports.

Every transaction message starts with one of these exact labels so the chat makes
it immediately clear which bot opened the order / emitted the signal:

    Pattern bot open
    Harmonic bot open
    Volume bot open

HarmonicBotResearch and VolumeBotResearch are research/analysis only (no live
orders); their "open" rows are logged candidates / analysis readings, not fills.
"""
from __future__ import annotations

BOT_OPEN_LABELS = {
    "pattern": "Pattern bot open",
    "harmonic": "Harmonic bot open",
    "volume": "Volume bot open",
}

# Magic -> bot key. PatternBot uses 123456/123457/123458 (core/scalp/hedge);
# HarmonicBotResearch uses 223460 (old preset) or 223461 (current preset).
# VolumeBotResearch places no orders; 223462 is reserved for future parity.
MAGIC_BOT = {
    123456: "pattern",
    123457: "pattern",
    123458: "pattern",
    223460: "harmonic",
    223461: "harmonic",
    223462: "volume",
}

PATTERN_MAGICS = (123456, 123457, 123458)
HARMONIC_MAGICS = (223460, 223461)
VOLUME_MAGICS = (223462,)

# Positions can only belong to bots that actually place orders.
WATCH_MAGICS = PATTERN_MAGICS + HARMONIC_MAGICS


def bot_open_label(magic=None, bot: str | None = None) -> str:
    """Resolve the exact 'X bot open' label from a magic or a bot key."""
    key = str(bot or "").strip().lower()
    if key in BOT_OPEN_LABELS:
        return BOT_OPEN_LABELS[key]
    try:
        m = int(magic or 0)
    except (TypeError, ValueError):
        m = 0
    bot_key = MAGIC_BOT.get(m)
    if bot_key:
        return BOT_OPEN_LABELS[bot_key]
    return f"Unknown bot open (magic {m})"
