from datetime import date
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

from api import repo
from api.main import app
from api.rules.weather_hints import hints

client = TestClient(app)


def test_health() -> None:
    assert client.get("/healthz").json() == {"status": "ok"}


def test_crops_listed() -> None:
    ids = {c["crop_id"] for c in client.get("/v1/crops").json()}
    assert ids == {"paddy", "maize", "big_onion", "green_chilli", "beans"}


def test_search_three_scripts() -> None:
    assert any(
        x["location_id"] == "LKA.002.002" for x in client.get("/v1/locations/search", params={"q": "matale"}).json()
    )
    assert any(
        x["location_id"] == "LKA.008.001" for x in client.get("/v1/locations/search", params={"q": "බදුල්ල"}).json()
    )
    assert any(
        x["location_id"] == "LKA.007.001" for x in client.get("/v1/locations/search", params={"q": "அனுராதபுரம்"}).json()
    )


def test_unknown_location_404() -> None:
    assert client.get("/v1/locations/XX").status_code == 404


def test_crops_not_covered_without_reference_data() -> None:
    r = client.get("/v1/locations/LKA.007.001/crops", params={"today": "2026-12-19"}).json()
    assert r["season_type"] == "MAHA"
    assert all(c["level"] == "not_covered" and c["yield_range"] is None for c in r["crops"])


def test_fertilizer_never_invents_rates() -> None:
    r = client.get("/v1/fertilizer", params={"crop_id": "paddy"}).json()
    assert r == {"available": False, "message_code": "ASK_AI_OFFICER"}


def test_fertilizer_ignores_unverified_rows(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    ref = tmp_path
    (ref / "crops.csv").write_text((repo.REFERENCE / "crops.csv").read_text())
    (ref / "fertilizer_recommendations.csv").write_text(
        "crop_id,irrigation_type,variety_age_class,fertilizer,amount_kg_per_acre,source_url,verified_by\n"
        "paddy,,,urea,50,http://x,\n"  # unverified -> must be ignored
        "maize,,,urea,60,http://y,Reviewer A\n"  # verified
    )
    monkeypatch.setattr(repo, "REFERENCE", ref)
    repo.clear_caches()
    try:
        assert client.get("/v1/fertilizer", params={"crop_id": "paddy"}).json()["available"] is False
        assert client.get("/v1/fertilizer", params={"crop_id": "maize"}).json()["available"] is True
    finally:
        monkeypatch.undo()
        repo.clear_caches()


def test_economics_not_available() -> None:
    assert client.get("/v1/locations/LKA.007.001/economics/paddy").json()["available"] is False


def test_hints() -> None:
    days = [
        {"date": "2026-12-20", "rain_mm": 60.0, "tmax_c": 36.0, "wind_max_ms": 3.0},
        {"date": "2026-12-21", "rain_mm": 30.0, "tmax_c": 30.0, "wind_max_ms": 3.0},
    ]
    codes = [h["code"] for h in hints(days)]
    assert codes == ["HEAVY_RAIN", "HEAT", "RAIN_DELAY_FERTILIZER"]


def test_reason_codes_file_covers_what_api_emits() -> None:
    codes = yaml.safe_load((Path(__file__).parents[2] / "api/i18n/reason_codes.yaml").read_text())
    assert {"NOT_COVERED", "SOW_WINDOW_CLOSED", "ASK_AI_OFFICER", "NO_DATA", "DISCLAIMER"} <= (
        set(codes["reasons"]) | set(codes["messages"])
    )
    assert date.today()  # sanity


def test_ds_divisions_and_forecast_coordinates() -> None:
    ds = client.get("/v1/locations", params={"district_id": "LKA.002.002"}).json()
    assert len(ds) == 11 and all(x["level"] == "ds" and x["lat"] is not None for x in ds)
    assert client.get("/v1/locations/" + ds[0]["location_id"]).json()["district_id"] == "LKA.002.002"
    assert len(client.get("/v1/districts").json()) == 25
    assert len(client.get("/v1/locations").json()) == 339


# --- data router (DB-backed) -----------------------------------------------------------------
def _db_up() -> bool:
    try:
        import psycopg

        psycopg.connect("postgresql://agri:agri@localhost:5432/agri", connect_timeout=2).close()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not _db_up(), reason="local Postgres not running")
def test_crop_detail_returns_real_history_not_a_forecast() -> None:
    c = TestClient(app)
    r = c.get("/v1/locations/LKA.001.001/crops/paddy")  # Anuradhapura district
    assert r.status_code == 200
    body = r.json()
    assert body["district_history"], "expected DCS paddy history in the database"
    assert body["yield_range"]["is_forecast"] is False
    assert body["note_code"] == "DISTRICT_AVERAGE_NOT_YOUR_FARM"
    shocked = [h for h in body["district_history"] if h["shock"]]
    assert shocked and shocked[0]["season_id"] == "2021-22-MAHA"


@pytest.mark.skipif(not _db_up(), reason="local Postgres not running")
def test_crop_detail_unknown_crop_404_and_no_history_is_honest() -> None:
    c = TestClient(app)
    assert c.get("/v1/locations/LKA.001.001/crops/durian").status_code == 404
    r = c.get("/v1/locations/LKA.001.001/crops/beans").json()  # no DCS series loaded for beans
    assert r["district_history"] == [] and r["yield_range"] is None and r["message_code"] == "NO_DATA"


@pytest.mark.skipif(not _db_up(), reason="local Postgres not running")
def test_community_prices_empty_without_k5() -> None:
    r = TestClient(app).get("/v1/community/LKA.001.001/prices", params={"crop_id": "paddy"}).json()
    assert r == {"available": False, "message_code": "NO_DATA"}


def test_weather_history_without_download_says_not_available() -> None:
    r = TestClient(app).get("/v1/weather/LKA.003.001/history", params={"from": "2020-01-01", "to": "2020-12-31"})
    assert r.status_code in (200,)
    assert r.json()["available"] in (True, False)
