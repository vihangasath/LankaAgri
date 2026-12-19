from pathlib import Path

import pytest
from agri_pipelines.sources import enso_oni
from agri_pipelines.validate import schemas

TEXT = (Path(__file__).parent / "fixtures" / "oni.ascii.txt").read_text()


def test_parse_oni_first_row() -> None:
    df = enso_oni.parse_oni(TEXT)
    first = df.iloc[0]
    assert first["season"] == "DJF" and first["value"] == -1.32
    assert first["month"].isoformat() == "1950-01-01"  # DJF centred on January
    schemas.climate_index.validate(df)


def test_parse_oni_rejects_garbage() -> None:
    with pytest.raises(ValueError):
        enso_oni.parse_oni("header\nnot a table\n")
