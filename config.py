"""Prop-firm rule presets.

FundingPips presets below were compiled from public pages (proptradingvibes.com summary dated Sep-Nov 2026 and
FundingPips' help centre). They CHANGE often (e.g. the 2-Step Standard 10% target was dropped in July 2026).
>>> ALWAYS confirm every number on your own FundingPips dashboard / help centre before trading. <<<
"""
from dataclasses import dataclass


@dataclass
class FirmRules:
    name: str
    account_size: float
    profit_target_pct: float          # 0 = no target (e.g. instant-funded)
    max_daily_loss_pct: float
    max_total_loss_pct: float
    min_trading_days: int
    trailing_drawdown: bool = False   # True = max loss trails equity peak (locks at start balance once +max_loss% up)
    news_blackout_min: int = 5        # firm's no-trade window around high-impact news
    weekend_holding_allowed: bool = True
    max_lots: float = 20.0            # FundingPips: 20 lots per ticket
    notes: str = ""


PRESETS = {
    # ---- FundingPips (verify on your dashboard!) ----
    "fp_2step_std_p1": FirmRules("FundingPips 2-Step Standard - Phase 1", 10000, 8, 5, 10, 3,
                                 notes="Daily loss 5% (3% option at checkout). Static max loss."),
    "fp_2step_std_p2": FirmRules("FundingPips 2-Step Standard - Phase 2", 10000, 5, 5, 10, 3),
    "fp_2step_std_3pct_p1": FirmRules("FundingPips 2-Step Standard (3% daily) - Phase 1", 10000, 8, 3, 10, 0),
    "fp_2step_flex_p1": FirmRules("FundingPips 2-Step Flex - Phase 1", 10000, 10, 4, 12, 1),
    "fp_2step_flex_p2": FirmRules("FundingPips 2-Step Flex - Phase 2", 10000, 8, 4, 12, 1),
    "fp_2step_pro_p1": FirmRules("FundingPips 2-Step Pro - Phase 1", 10000, 6, 3, 6, 0),
    "fp_1step_flex": FirmRules("FundingPips 1-Step Flex", 10000, 12, 3, 12, 0,
                               notes="Daily loss 2% or 3% (chosen at checkout)."),
    "fp_zero": FirmRules("FundingPips Zero (instant funded)", 10000, 0, 3, 5, 0, trailing_drawdown=True,
                         news_blackout_min=10, weekend_holding_allowed=False,
                         notes="Trailing max loss; no positions open/close within 10 min of high-impact news; "
                               "all positions must be closed before Friday close."),
    # ---- generic examples ----
    "generic_phase1": FirmRules("Generic 2-step, Phase 1", 10000, 8, 5, 10, 4),
    "generic_1step_trailing": FirmRules("Generic 1-step (trailing)", 10000, 10, 3, 6, 3, trailing_drawdown=True),
}

DEFAULT_FIRM = "fp_2step_std_p1"
DEFAULT_WATCHLIST = ["EURUSD", "GBPUSD", "XAUUSD", "US30", "NAS100", "USDJPY"]
BOOK_TFS = ["1h", "4h"]            # timeframes whose validated strategies vote in the daily consensus

# PipPilot's own safety buffers (deliberately stricter than the firm's limits)
BASE_RISK_PCT = 0.5        # risk per trade, % of equity
SELF_DAILY_STOP_PCT = 2.0  # own daily stop (capped at 40% of the firm's daily limit)
NEWS_BUFFER_MIN = 30       # stay out +/- this many minutes around high-impact news
MIN_SCORE = 65             # (single-symbol main.py) minimum setup score
TAKE_SCORE = 60            # (daily.py) minimum confluence score for TAKE
PLATFORM_UTC_OFFSET_H = 2  # your platform's server-time offset (daily loss resets at 00:00 platform time) - VERIFY
