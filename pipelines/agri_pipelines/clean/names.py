"""Map source spellings to canonical IDs. Unmapped names raise (docs/02 B3)."""

from __future__ import annotations

import csv
import re

from agri_pipelines import config


class UnmappedNameError(ValueError):
    pass


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip().lower().replace("’", "'"))


def _load(filename: str, key: str, value: str) -> dict[str, str]:
    out: dict[str, str] = {}
    with (config.REFERENCE / filename).open() as f:
        lines = (ln for ln in f if not ln.startswith("#"))
        for row in csv.DictReader(lines):
            out[_norm(row[key])] = row[value]
    return out


def district_id(name: str) -> str:
    table = _load("admin_aliases.csv", "alias", "target_id")
    # canonical names from districts.csv are aliases too
    with (config.REFERENCE / "districts.csv").open() as f:
        for row in csv.DictReader(f):
            table.setdefault(_norm(row["name_en"]), row["district_id"])
    try:
        return table[_norm(name)]
    except KeyError:
        raise UnmappedNameError(f"unmapped district name: {name!r}") from None


def crop_id(name: str) -> str:
    table = _load("crop_aliases.csv", "alias", "crop_id")
    try:
        return table[_norm(name)]
    except KeyError:
        raise UnmappedNameError(f"unmapped crop name: {name!r}") from None
