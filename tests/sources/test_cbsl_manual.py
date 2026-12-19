"""Uses a DCS PDF as a stand-in file: this tests the drop-folder mechanics, NOT any CBSL layout."""

import shutil
from pathlib import Path

import pytest
from agri_pipelines import config
from agri_pipelines.sources import cbsl_prices

SAMPLE = next((Path(__file__).parent / "fixtures").glob("*2024*.pdf"), None)


@pytest.fixture
def sandbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(config, "RAW", tmp_path / "raw")
    monkeypatch.setattr(config, "INTERIM", tmp_path / "interim")
    return tmp_path


@pytest.mark.skipif(SAMPLE is None, reason="no PDF fixture")
def test_register_copies_raw_and_never_overwrites(sandbox: Path) -> None:
    assert SAMPLE is not None
    r = cbsl_prices.register(SAMPLE, today="2026-01-01")
    assert r.raw_path.exists() and r.text_path.exists() and r.n_pages >= 1
    assert r.raw_path.with_name(r.raw_path.name + ".manifest.json").exists()
    cbsl_prices.register(SAMPLE, today="2026-01-01")  # identical content: fine, idempotent
    other = sandbox / SAMPLE.name
    other.write_bytes(SAMPLE.read_bytes() + b"\n%changed")
    with pytest.raises(FileExistsError):
        cbsl_prices.register(other, today="2026-01-01")


@pytest.mark.skipif(SAMPLE is None, reason="no PDF fixture")
def test_parse_refuses_unknown_layout(sandbox: Path) -> None:
    assert SAMPLE is not None
    shutil.copy2(SAMPLE, sandbox / "x.pdf")
    r = cbsl_prices.register(sandbox / "x.pdf", today="2026-01-01")
    with pytest.raises(cbsl_prices.NoParserForLayout):
        cbsl_prices.parse(r)
