"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { ArrowRight, CardArt, HeroArt, InfoIcon, WarnIcon, WeatherIcon } from "@/components/art";
import { CROP_PHOTOS, PHOTO } from "@/lib/photos";
import { api, type CropsResponse, type Forecast, type Location } from "@/lib/api";
import { localName, useI18n } from "@/lib/i18n";

const LOCALES = { en: "en-GB", si: "si-LK", ta: "ta-LK" } as const;

export default function Home() {
  const { lang, t } = useI18n();
  const [districts, setDistricts] = useState<Location[]>([]);
  const [divisions, setDivisions] = useState<Location[]>([]);
  const [districtId, setDistrictId] = useState<string>("");
  const [divisionId, setDivisionId] = useState<string>("");
  const locId = divisionId || districtId;
  const [forecast, setForecast] = useState<Forecast | null>(null);
  const [crops, setCrops] = useState<CropsResponse | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api.districts().then((l) => {
      setDistricts(l);
      const saved = localStorage.getItem("district");
      if (saved && l.some((x) => x.location_id === saved)) setDistrictId(saved);
    }).catch(() => setError(true));
  }, []);

  useEffect(() => {
    setDivisionId("");
    setDivisions([]);
    if (!districtId) return;
    localStorage.setItem("district", districtId);
    api.divisions(districtId).then((d) => {
      setDivisions(d);
      const saved = localStorage.getItem("division");
      if (saved && d.some((x) => x.location_id === saved)) setDivisionId(saved);
    }).catch(() => setError(true));
  }, [districtId]);

  useEffect(() => {
    if (!locId) { setForecast(null); setCrops(null); return; }
    localStorage.setItem("location", locId);
    if (divisionId) localStorage.setItem("division", divisionId); else localStorage.removeItem("division");
    setError(false); setForecast(null); setCrops(null);
    api.forecast(locId).then(setForecast).catch(() => setError(true));
    api.crops(locId).then(setCrops).catch(() => setError(true));
  }, [locId, divisionId]);

  const sortedDistricts = [...districts].sort((a, b) => Number(b.is_pilot) - Number(a.is_pilot) || a.name_en.localeCompare(b.name_en));
  const sortedDivisions = [...divisions].sort((a, b) => a.name_en.localeCompare(b.name_en));

  return (
    <Shell>
      {/* ── Hero ── */}
      <section className="hero">
        <HeroArt />
        <div className="container hero-in">
          <div className="hero-copy">
            <p className="eyebrow">{t("heroEyebrow")}</p>
            <h1 className="display">{t("heroA")} <span className="em">{t("heroEm")}</span> {t("heroB")}</h1>
            <p className="hero-lead">{t("heroLead")}</p>
            <div className="hero-actions">
              <a className="btn btn-light" href="#start">{t("heroCta")}</a>
              <a className="btn btn-ghost" href="#how">{t("heroSecondary")}</a>
            </div>
          </div>
        </div>
      </section>

      {/* ── Location picker ── */}
      <div className="container picker-wrap">
        <div className="picker" id="start">
          <div>
            <h2>{t("pickTitle")}</h2>
            <p className="lead">{t("pickLead")}</p>
          </div>
          <div className="field">
            <label htmlFor="district">{t("chooseDistrict")}</label>
            <select id="district" className="select" value={districtId} onChange={(e) => setDistrictId(e.target.value)}>
              <option value="">—</option>
              {sortedDistricts.map((l) => <option key={l.location_id} value={l.location_id}>{localName(l, lang)}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="division">{t("chooseDivision")}</label>
            <select id="division" className="select" value={divisionId} disabled={!districtId} onChange={(e) => setDivisionId(e.target.value)}>
              <option value="">{t("wholeDistrict")}</option>
              {sortedDivisions.map((l) => <option key={l.location_id} value={l.location_id}>{localName(l, lang)}</option>)}
            </select>
          </div>
          <p className="picker-note">{t("districtNote")}</p>
        </div>
        <div className="stats" aria-label="Highlights">
          <div className="stat"><b>{t("statLangV")}</b><span>{t("statLang")}</span></div>
          <div className="stat"><b>{t("statDistrictsV")}</b><span>{t("statDistricts")}</span></div>
          <div className="stat"><b>{t("statSourceV")}</b><span>{t("statSource")}</span></div>
        </div>
      </div>

      <div className="container">
        {error && <p role="alert" className="notice" style={{ marginTop: 32 }}>{t("error")}</p>}

        {/* ── Now: weather ── */}
        <section className="section" id="now">
          <div className="section-head">
            <span className="eyebrow">{t("labelNow")}</span>
            <h2 className="h2">{t("weather")}</h2>
            <p className="section-lead">{t("weatherLead")}</p>
          </div>
          {!locId && <div className="empty">{t("noWeather")}</div>}
          {locId && !forecast && !error && (
            <div className="weather" aria-busy="true" aria-label={t("loading")}>
              {Array.from({ length: 7 }, (_, i) => <div key={i} className="skeleton" style={{ height: 210 }} />)}
            </div>
          )}
          {forecast?.available === false && <div className="empty">{t("notAvailable")}</div>}
          {forecast?.available && (
            <>
              <div className="weather">
                {forecast.days.map((d, i) => {
                  const prob = d.rain_prob_pct ?? 0;
                  const dt = new Date(d.date);
                  return (
                    <div key={d.date} className={`day ${i === 0 ? "first" : ""}`}>
                      <span className="dow">{i === 0 ? t("today") : dt.toLocaleDateString(LOCALES[lang], { weekday: "short" })}</span>
                      <span className="date">{dt.toLocaleDateString(LOCALES[lang], { day: "numeric", month: "short" })}</span>
                      <WeatherIcon rain={d.rain_mm} hot={(d.tmax_c ?? 0) >= 35} />
                      <span className="temp">{d.tmax_c?.toFixed(0) ?? "–"}°<small> / {d.tmin_c?.toFixed(0) ?? "–"}°</small></span>
                      <span className="rain">{d.rain_mm?.toFixed(0) ?? "–"} mm</span>
                      <span className="meter" aria-hidden="true"><i style={{ width: `${Math.min(100, prob)}%` }} /></span>
                      <span className="prob">{d.rain_prob_pct ?? "–"}% {t("chance")}</span>
                    </div>
                  );
                })}
              </div>
              {forecast.hints.length > 0 && (
                <div className="alerts">
                  {forecast.hints.map((h, i) => (
                    <div className={`alert ${h.code === "RAIN_DELAY_FERTILIZER" ? "" : "warn"}`} key={i} role="status">
                      <span style={{ width: 22, height: 22, display: "block" }}>{h.code === "RAIN_DELAY_FERTILIZER" ? <InfoIcon /> : <WarnIcon />}</span>
                      <span>{t(`hint_${h.code}`)} ({new Date(h.date).toLocaleDateString(LOCALES[lang], { day: "numeric", month: "short" })})</span>
                    </div>
                  ))}
                </div>
              )}
              <p className="asof">{t("asOf")} {forecast.as_of.slice(0, 10)} · {t("source")}: Open-Meteo</p>
            </>
          )}
        </section>

        {/* ── This season: crops ── */}
        <section className="section" id="season">
          <div className="section-head">
            <span className="eyebrow">{t("labelSeason")}</span>
            <h2 className="h2">{crops ? `${t("crops")} · ${t(`season_${crops.season_type}`)}` : t("crops")}</h2>
            <p className="section-lead">{t("seasonLead")}</p>
          </div>
          {!locId && <div className="empty">{t("noCrops")}</div>}
          {locId && !crops && !error && (
            <div className="cards" aria-busy="true">{[0, 1, 2].map((i) => <div key={i} className="skeleton" style={{ height: 320 }} />)}</div>
          )}
          {crops && (
            <>
              <div className="cards">
                {crops.crops.map((c, i) => (
                  <Link key={c.crop_id} href={`/crops/${c.crop_id}`} className="card">
                    <CardArt photo={CROP_PHOTOS[c.crop_id]} kind={(["recommended", "possible", "not_recommended"].includes(c.level) ? c.level : "not_covered") as "recommended"} seed={i} />
                    <div className="card-body">
                      <span className={`card-label ${c.level}`}>{t(`level_${c.level}`)}</span>
                      <h3 className="card-title">{localName(c, lang)}</h3>
                      <ul className="reasons">{c.reasons.map((r) => <li key={r}>{t(`reason_${r}`)}</li>)}</ul>
                      <span className="card-link">{t("viewCrop")} <span style={{ width: 18, height: 18, display: "block" }}><ArrowRight /></span></span>
                    </div>
                  </Link>
                ))}
              </div>
              <p className="asof">{t("noRanking")} · {t("asOf")} {crops.as_of}</p>
            </>
          )}
        </section>

        {/* ── Tools: People / Products / Planet-style tiles ── */}
        <section className="section" id="tools">
          <div className="tiles">
            <article className="tile tile-dark">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="tile-photo" src={PHOTO.terrace} alt="" loading="lazy" />
              <span className="tile-num">{t("labelFertilizer")}</span>
              <h3>{t("tileFertTitle")}</h3>
              <p>{t("tileFertText")}</p>
              <a className="btn btn-primary" href="#season">{t("tileLink")}</a>
            </article>
            <article className="tile tile-lime">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="tile-photo" src={PHOTO.market} alt="" loading="lazy" />
              <span className="tile-num">{t("labelMoney")}</span>
              <h3>{t("tileMoneyTitle")}</h3>
              <p>{t("tileMoneyText")}</p>
              <a className="btn btn-primary" href="#season">{t("tileLink")}</a>
            </article>
            <article className="tile tile-white">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img className="tile-photo" src={PHOTO.tea} alt="" loading="lazy" />
              <span className="tile-num">{t("labelReports")}</span>
              <h3>{t("tileReportTitle")}</h3>
              <p>{t("tileReportText")}</p>
              <Link className="btn btn-primary" href="/reports">{t("tileLink")}</Link>
            </article>
          </div>
        </section>

        {/* ── How it works ── */}
        <section className="section" id="how">
          <div className="split">
            <div>
              <h2 className="h2">{t("howTitle")}</h2>
              <ol className="steps">
                <li><div><h3>{t("how1T")}</h3><p>{t("how1D")}</p></div></li>
                <li><div><h3>{t("how2T")}</h3><p>{t("how2D")}</p></div></li>
                <li><div><h3>{t("how3T")}</h3><p>{t("how3D")}</p></div></li>
              </ol>
            </div>
            <div className="split-art">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={PHOTO.hills} alt="" loading="lazy" />
            </div>
          </div>
        </section>

        <section className="band">
          <h2 className="h2">{t("principleTitle")}</h2>
          <p>{t("principleText")}</p>
        </section>
        <div className="bottom-gap" />
      </div>
    </Shell>
  );
}
