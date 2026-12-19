"""L1 suitability rules (docs/05). Deterministic; reasons are CODES translated in the UI.

With no verified reference rows the answer is NOT_COVERED - never a guess (CLAUDE.md rule 1).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

LEVELS = ["not_recommended", "possible", "recommended"]


@dataclass(frozen=True)
class Requirements:
    t_opt_min: float | None = None
    t_opt_max: float | None = None
    t_abs_min: float | None = None
    t_abs_max: float | None = None
    rain_opt_min_mm: float | None = None
    rain_opt_max_mm: float | None = None
    drought_tolerance: str | None = None  # low|medium|high


@dataclass(frozen=True)
class SowingWindow:
    start_doy: int
    end_doy: int
    duration_days: int | None = None


@dataclass
class Suitability:
    crop_id: str
    level: str  # recommended|possible|not_recommended|not_covered
    reasons: list[str] = field(default_factory=list)
    sowing_status: str | None = None  # open|closed|upcoming|None
    duration_days: int | None = None


def _down(level: str) -> str:
    return LEVELS[max(0, LEVELS.index(level) - 1)]


def _range_check(
    value: float | None,
    opt: tuple[float | None, float | None],
    absolute: tuple[float | None, float | None],
    low_code: str,
    high_code: str,
) -> tuple[int, list[str]]:
    """Return (levels to downgrade, reasons). 3 = outside absolute -> not_recommended."""
    if value is None:
        return 0, []
    a_lo, a_hi = absolute
    o_lo, o_hi = opt
    if (a_lo is not None and value < a_lo) or (a_hi is not None and value > a_hi):
        return 3, [low_code if (a_lo is not None and value < a_lo) else high_code]
    if o_lo is not None and value < o_lo:
        return 1, [low_code]
    if o_hi is not None and value > o_hi:
        return 1, [high_code]
    return 0, []


def sowing_status(window: SowingWindow, today: date) -> str:
    doy = today.timetuple().tm_yday
    s, e = window.start_doy, window.end_doy
    if s <= e:  # window inside one calendar year
        if s <= doy <= e:
            return "open"
        return "upcoming" if doy < s else "closed"
    # window wraps the year end (e.g. Maha: Oct -> Jan)
    return "open" if doy >= s or doy <= e else "upcoming"


def assess(
    crop_id: str,
    base_class: str | None,
    req: Requirements | None,
    window: SowingWindow | None,
    today: date,
    *,
    season_mean_temp_c: float | None = None,
    season_rain_mm: float | None = None,
    outlook_p_below: float | None = None,
) -> Suitability:
    if base_class is None:
        return Suitability(crop_id, "not_covered", ["NOT_COVERED"])
    level = base_class
    reasons = [
        {"recommended": "AEZ_RECOMMENDED", "possible": "AEZ_POSSIBLE", "not_recommended": "AEZ_NOT_RECOMMENDED"}[
            base_class
        ]
    ]

    if req is not None and level != "not_recommended":
        down_t, why_t = _range_check(
            season_mean_temp_c,
            (req.t_opt_min, req.t_opt_max),
            (req.t_abs_min, req.t_abs_max),
            "TEMP_BELOW_OPT",
            "TEMP_ABOVE_OPT",
        )
        down_r, why_r = _range_check(
            season_rain_mm, (req.rain_opt_min_mm, req.rain_opt_max_mm), (None, None), "RAIN_BELOW_OPT", "RAIN_ABOVE_OPT"
        )
        for _ in range(min(down_t + down_r, 3)):
            level = _down(level)
        reasons += why_t + why_r
        if req.drought_tolerance == "low" and outlook_p_below is not None and outlook_p_below >= 0.45:
            reasons.append("OUTLOOK_BELOW_NORMAL_RAIN")

    status = None
    duration = None
    if window is not None:
        status = sowing_status(window, today)
        duration = window.duration_days
        if status == "closed":
            reasons.append("SOW_WINDOW_CLOSED")
    return Suitability(crop_id, level, reasons, status, duration)
