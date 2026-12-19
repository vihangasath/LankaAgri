"""All user-facing codes must have text in si, ta and en (CLAUDE.md rule 20)."""

import json
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[2]
MSG = {lang: json.loads((ROOT / f"web/messages/{lang}.json").read_text()) for lang in ("en", "si", "ta")}
CODES = yaml.safe_load((ROOT / "api/i18n/reason_codes.yaml").read_text())


def test_same_keys_in_all_languages() -> None:
    assert set(MSG["en"]) == set(MSG["si"]) == set(MSG["ta"])


def test_no_empty_strings() -> None:
    for lang, m in MSG.items():
        assert all(v.strip() for v in m.values()), lang


def test_every_code_is_translated() -> None:
    for lang, m in MSG.items():
        for r in CODES["reasons"]:
            assert f"reason_{r}" in m, (lang, r)
        for h in CODES["hints"]:
            assert f"hint_{h}" in m, (lang, h)
        for c in CODES["messages"]:
            assert c in m, (lang, c)
