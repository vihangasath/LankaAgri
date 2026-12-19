from pathlib import Path

import pandas as pd
import pytest
from agri_pipelines.geo import locations

FIX = Path(__file__).parent / "fixtures"


def _sheets() -> dict[str, pd.DataFrame]:
    return {
        "lka_admin1": pd.read_csv(FIX / "hdx_a1_sample.csv"),
        "lka_admin2": pd.read_csv(FIX / "hdx_a2_sample.csv"),
        "lka_admin3": pd.read_csv(FIX / "hdx_a3_sample.csv"),
    }


def test_district_names_cleaned_and_pilot_flag() -> None:
    _, districts, _ = locations.build_tables(_sheets())
    matale = districts[districts["name_en"] == "Matale"].iloc[0]
    assert matale["district_id"] == "LKA.002.002"
    assert matale["name_si"] == "මාතලේ" and matale["name_ta"] == "மாத்தளை"
    assert bool(matale["is_pilot"]) is True
    assert bool(districts[districts["name_en"] == "Kandy"].iloc[0]["is_pilot"]) is False


def test_ds_divisions_link_to_district() -> None:
    _, districts, locs = locations.build_tables(_sheets())
    assert len(locs) == 11 and set(locs["district_id"]) == {"LKA.002.002"}
    assert locs["location_id"].str.startswith("LKA.002.002.").all()
    assert locs["is_pilot"].all()


def test_validate_rejects_wrong_counts() -> None:
    p, d, loc = locations.build_tables(_sheets())
    with pytest.raises(ValueError, match="expected 25 districts"):
        locations.validate(p, d, loc)
