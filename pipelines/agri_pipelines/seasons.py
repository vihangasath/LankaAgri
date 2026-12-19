"""Season IDs and the generated reference/seasons.csv (1979 -> 2030).

Nominal calendar split used for bookkeeping only: Maha Oct 1 - Mar 31, Yala Apr 1 - Sep 30.
Real sowing windows differ by zone and live in reference/crop_calendar.csv.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date

from agri_pipelines.config import REFERENCE


@dataclass(frozen=True)
class Season:
    season_id: str
    season_type: str  # MAHA | YALA
    start_date: date
    end_date: date


def maha(start_year: int) -> Season:
    sid = f"{start_year}-{(start_year + 1) % 100:02d}-MAHA"
    return Season(sid, "MAHA", date(start_year, 10, 1), date(start_year + 1, 3, 31))


def yala(year: int) -> Season:
    return Season(f"{year}-YALA", "YALA", date(year, 4, 1), date(year, 9, 30))


def season_for(d: date) -> Season:
    """Season that contains date d (nominal calendar)."""
    if d.month >= 10:
        return maha(d.year)
    if d.month <= 3:
        return maha(d.year - 1)
    return yala(d.year)


def next_season(s: Season) -> Season:
    if s.season_type == "MAHA":
        return yala(s.end_date.year)
    return maha(s.start_date.year)


def all_seasons(first_year: int = 1979, last_year: int = 2030) -> list[Season]:
    out: list[Season] = []
    for y in range(first_year, last_year + 1):
        out.append(yala(y))
        out.append(maha(y))
    return sorted(out, key=lambda s: s.start_date)


def write_csv() -> None:
    path = REFERENCE / "seasons.csv"
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["season_id", "season_type", "start_date", "end_date"])
        for s in all_seasons():
            w.writerow([s.season_id, s.season_type, s.start_date, s.end_date])


if __name__ == "__main__":
    write_csv()
