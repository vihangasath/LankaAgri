"""`agri` command line. Every command writes a pipeline_runs row (docs/03 section 2)."""

from __future__ import annotations

import csv
import json
from datetime import date

import pandas as pd
import typer

from agri_pipelines import config, runs, seasons
from agri_pipelines.provenance import Provenance, now_utc, stamp
from agri_pipelines.sources import enso_oni, openmeteo
from agri_pipelines.validate import schemas

app = typer.Typer(help="Lanka Agri data pipelines", no_args_is_help=True)

SOURCES = {
    "openmeteo_archive": "daily",
    "enso_oni": "monthly",
    "dcs_paddy": "seasonal",
}


@app.command("sources")
def list_sources() -> None:
    """Show known sources and their last run."""
    last = {r["source_id"]: r for r in runs.last_runs()}
    for sid, cadence in SOURCES.items():
        r = last.get(sid)
        typer.echo(f"{sid:20s} {cadence:8s} last={r['status'] + ' ' + r['finished_at'] if r else 'never'}")


@app.command("seasons")
def build_seasons() -> None:
    """Regenerate reference/seasons.csv."""
    seasons.write_csv()
    typer.echo("wrote reference/seasons.csv")


def _pilot_districts() -> list[dict[str, str]]:
    with (config.REFERENCE / "districts.csv").open() as f:
        return [r for r in csv.DictReader(f) if r["is_pilot"] == "true"]


@app.command("run")
def run_source(
    source_id: str,
    from_date: str = typer.Option("2024-01-01", "--from"),
    to_date: str = typer.Option(None, "--to"),
    lat: float = typer.Option(None, help="openmeteo_archive: latitude"),
    lon: float = typer.Option(None, help="openmeteo_archive: longitude"),
    name: str = typer.Option("point", help="openmeteo_archive: label used in the output file"),
    dry_run: bool = typer.Option(False, "--dry-run"),
    limit: int = typer.Option(None, help="dcs_paddy: only the most recent N seasons"),
) -> None:
    """Run one source: download -> raw -> parse -> validate -> processed."""
    if source_id not in SOURCES:
        raise typer.BadParameter(f"unknown source {source_id!r}; see `agri sources`")
    with runs.pipeline_run(source_id, SOURCES[source_id]) as run:
        if source_id == "dcs_paddy":
            from agri_pipelines.sources import dcs_paddy

            df, failures = dcs_paddy.ingest(limit=limit)
            run.rows_in = run.rows_out = len(df)
            run.checks_failed = [f"{f['season_id']}: {f['error']}" for f in failures]
            typer.echo(f"{df['season_id'].nunique()} seasons parsed, {len(failures)} failed")
            for f in failures:
                typer.echo(f"  FAILED {f['season_id']}: {f['error']}")
            if not dry_run:
                out = config.PROCESSED / "dcs_paddy"
                out.mkdir(parents=True, exist_ok=True)
                df = stamp(
                    df.drop(columns=["source_id", "is_estimated", "source_url"]),
                    Provenance("dcs_paddy", dcs_paddy.INDEX_URL, now_utc(), run.run_id),
                ).merge(
                    df[["district_id", "season_id", "irrigation_type", "source_url"]].rename(
                        columns={"source_url": "pdf_url"}
                    ),
                    on=["district_id", "season_id", "irrigation_type"],
                )
                df.to_csv(out / "crop_stats.csv", index=False)
                (out / "failures.json").write_text(json.dumps(failures, indent=2))
                typer.echo(f"wrote {len(df)} rows -> data/processed/dcs_paddy/crop_stats.csv")
            return
        if source_id == "enso_oni":
            from agri_pipelines.raw import fetch_raw

            path = fetch_raw("enso_oni", enso_oni.URL, "oni.ascii.txt")
            df = enso_oni.parse_oni(path.read_text())
            schemas.climate_index.validate(df)
            df = stamp(df, Provenance("enso_oni", enso_oni.URL, now_utc(), run.run_id))
        else:
            if lat is None or lon is None:
                raise typer.BadParameter(
                    "--lat and --lon are required (DS-division centroids arrive with `agri build locations`)"
                )
            from agri_pipelines.raw import fetch_raw

            end = to_date or date.today().isoformat()
            params = {
                "latitude": f"{lat}",
                "longitude": f"{lon}",
                "start_date": from_date,
                "end_date": end,
                "daily": openmeteo.ARCHIVE_DAILY,
                "timezone": "Asia/Colombo",
            }
            path = fetch_raw(
                "openmeteo_archive", openmeteo.ARCHIVE_URL, f"{name}_{from_date}_{end}.json", params=params
            )
            df = openmeteo.load_archive_file(path)
            schemas.weather_daily.validate(df)
            df = stamp(
                df,
                Provenance(
                    "openmeteo_archive",
                    openmeteo.ARCHIVE_URL,
                    now_utc(),
                    run.run_id,
                    is_estimated=False,
                    estimation_method="grid_direct",
                ),
            )
        run.rows_in = run.rows_out = len(df)
        if dry_run:
            typer.echo(f"[dry-run] {len(df)} rows validated; nothing written")
            return
        out = config.PROCESSED / source_id
        out.mkdir(parents=True, exist_ok=True)
        target = out / f"{name if source_id != 'enso_oni' else 'oni'}.csv"
        df.to_csv(target, index=False)  # Parquet once pyarrow is added; CSV keeps the dependency list small
        typer.echo(f"wrote {len(df)} rows -> {target.relative_to(config.ROOT)}")


@app.command("build-locations")
def build_locations() -> None:
    """Task 1.1: provinces/districts/DS divisions from the HDX gazetteer + geometry -> reference/*.csv."""
    from agri_pipelines.geo import locations
    from agri_pipelines.raw import fetch_raw

    base = "https://data.humdata.org/dataset/0bedcaf3-88cd-4591-b9d5-5d3220e26abf/resource"
    xlsx = fetch_raw(
        "hdx_admin",
        f"{base}/2a50d0af-7f0c-48d4-a998-d030939a5d33/download/lka_admin_boundaries.xlsx",
        "lka_admin_boundaries.xlsx",
    )
    fetch_raw(
        "hdx_admin",
        f"{base}/3bc0e89f-92c9-42f7-86f6-062949cbf8f1/download/lka_admin_boundaries.gdb.zip",
        "lka_admin_boundaries.gdb.zip",
    )
    counts = locations.build_reference(xlsx.parent, config.REFERENCE)
    typer.echo(f"wrote reference tables: {counts}")


@app.command("load")
def load(what: str = typer.Argument(help="reference | dcs_paddy | enso_oni | all")) -> None:
    """Upsert reference tables / processed data into Postgres (DATABASE_URL, default local docker)."""
    from agri_pipelines.load import postgres as pg

    targets = ["reference", "enso_oni", "dcs_paddy"] if what == "all" else [what]
    with pg.connect() as conn:
        for t in targets:
            run_id = pg.start_run(conn, f"load_{t}", "manual")
            try:
                if t == "reference":
                    counts = pg.load_reference(conn)
                    rows = sum(counts.values())
                elif t == "dcs_paddy":
                    rows = pg.load_crop_stats(conn, config.PROCESSED / "dcs_paddy" / "crop_stats.csv")
                elif t == "enso_oni":
                    rows = pg.load_climate_indices(conn, config.PROCESSED / "enso_oni" / "oni.csv")
                else:
                    raise typer.BadParameter(f"unknown load target {t!r}")
                pg.finish_run(conn, run_id, "success", rows)
                conn.commit()
                typer.echo(f"loaded {t}: {rows} rows")
            except Exception as exc:
                conn.rollback()
                pg.finish_run(conn, run_id, "failed", 0, f"{type(exc).__name__}: {exc}")
                conn.commit()
                raise


@app.command("db-counts")
def db_counts() -> None:
    """Row counts of the main tables."""
    from agri_pipelines.load import postgres as pg

    with pg.connect() as conn:
        for t, n in pg.table_counts(conn).items():
            typer.echo(f"{t:24s} {n}")


@app.command("weather-history")
def weather_history(
    district: str = typer.Argument(
        help="district name (e.g. Matale), 'pilot' (DS divisions) or 'districts' (25 points)"
    ),
    from_date: str = typer.Option("1991-01-01", "--from"),
    to_date: str = typer.Option(None, "--to", help="default: 7 days ago (archive lags a few days)"),
) -> None:
    """Daily weather history per DS division of a district -> data/processed/weather_daily/<location_id>.parquet."""
    from datetime import timedelta

    from agri_pipelines.clean import names

    end = to_date or (date.today() - timedelta(days=7)).isoformat()
    locs = pd.read_csv(config.REFERENCE / "locations.csv", dtype=str)
    sub = "weather_daily"
    if district == "districts":  # one representative point per district (model training features)
        locs = pd.read_csv(config.REFERENCE / "districts.csv", dtype=str).rename(columns={"district_id": "location_id"})
        sub = "weather_daily_district"
    elif district == "pilot":
        locs = locs[locs["is_pilot"] == "true"]
    else:
        locs = locs[locs["district_id"] == names.district_id(district)]
    out = config.PROCESSED / sub
    out.mkdir(parents=True, exist_ok=True)
    with runs.pipeline_run("openmeteo_archive", "daily") as run:
        total = 0
        for r in locs.to_dict("records"):
            lid = str(r["location_id"])
            if (out / f"{lid}.parquet").exists():
                typer.echo(f"{lid}: already downloaded, skipping")
                continue
            df = openmeteo.ingest_location(lid, float(str(r["lat"])), float(str(r["lon"])), from_date, end)
            df = stamp(
                df,
                Provenance("openmeteo_archive", openmeteo.ARCHIVE_URL, now_utc(), run.run_id, False, "grid_direct"),
            )
            df.insert(0, "location_id", lid)
            df.to_parquet(out / f"{lid}.parquet", index=False)
            total += len(df)
            typer.echo(f"{lid} {r['name_en']}: {len(df)} days")
        run.rows_in = run.rows_out = total


@app.command("train-yield")
def train_yield(crop: str = typer.Argument("paddy"), register: bool = typer.Option(False, "--register")) -> None:
    """Rolling-origin evaluation + promotion gate for the yield-anomaly model. --register writes ml.models."""
    from agri_pipelines.load import postgres as pg
    from ml import train as ml_train

    conn = pg.connect() if register else None
    try:
        rep = ml_train.train(crop, conn, register)
    except (FileNotFoundError, ValueError) as exc:
        typer.echo(f"Cannot train yet: {exc}")
        raise typer.Exit(1) from exc
    if conn is not None:
        conn.commit()
    typer.echo(f"{rep.crop_id}: {rep.n_districts} districts, {rep.n_rows} labelled district-seasons")
    for name, m in rep.metrics.items():
        typer.echo(f"  {name:9s} n={m.n} MAE={m.mae_kg_ha:.0f} kg/ha MAPE={m.mape:.1%} coverage={m.coverage_p10_p90}")
    typer.echo(f"gate: {'PASSED' if rep.gate.passed else 'REJECTED'} {'; '.join(rep.gate.reasons)}")


@app.command("cbsl-inspect")
def cbsl_inspect() -> None:
    """Register manually downloaded CBSL price-report PDFs (data/manual/cbsl_price_reports/) and show their layouts."""
    from agri_pipelines.sources import cbsl_prices

    pdfs = sorted(cbsl_prices.DROP_DIR.glob("*.pdf"))
    if not pdfs:
        typer.echo(
            f"No PDFs in {cbsl_prices.DROP_DIR}. CBSL blocks automated downloads: save sample reports there by hand."
        )
        raise typer.Exit(1)
    for pdf in pdfs:
        r = cbsl_prices.register(pdf)
        try:
            cbsl_prices.parse(r)
        except cbsl_prices.NoParserForLayout as exc:
            typer.echo(f"{pdf.name}: {r.n_pages} pages, layout {r.fingerprint}; text dumped to {r.text_path}\n  {exc}")


@app.command("validate-reference")
def validate_reference() -> None:
    """Sanity-check reference tables (unique keys, known foreign keys)."""
    problems: list[str] = []
    districts = pd.read_csv(config.REFERENCE / "districts.csv", dtype=str)
    crops = pd.read_csv(config.REFERENCE / "crops.csv", dtype=str)
    aliases = pd.read_csv(config.REFERENCE / "crop_aliases.csv", dtype=str)
    if districts.district_id.duplicated().any():
        problems.append("duplicate district_id")
    if len(districts) != 25:
        problems.append(f"expected 25 districts, got {len(districts)}")
    if not set(aliases.crop_id) <= set(crops.crop_id):
        problems.append("crop_aliases references unknown crop_id")
    fert = pd.read_csv(config.REFERENCE / "fertilizer_recommendations.csv", dtype=str)
    if len(fert) and fert["verified_by"].isna().any():
        problems.append("fertilizer rows without verified_by (rule 5)")
    if problems:
        for p in problems:
            typer.echo(f"FAIL {p}")
        raise typer.Exit(1)
    typer.echo("reference tables OK")


if __name__ == "__main__":
    app()
