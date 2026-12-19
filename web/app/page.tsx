"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { api, type CropsResponse, type Forecast, type Location } from "@/lib/api";
import { localName, useI18n } from "@/lib/i18n";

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
    if (!locId) return;
    localStorage.setItem("location", locId);
    if (divisionId) localStorage.setItem("division", divisionId); else localStorage.removeItem("division");
    setError(false); setForecast(null); setCrops(null);
    api.forecast(locId).then(setForecast).catch(() => setError(true));
    api.crops(locId).then(setCrops).catch(() => setError(true));
  }, [locId, divisionId]);

  return (
    <Shell>
      <div className="card">
        <label htmlFor="loc"><h2>{t("chooseDistrict")}</h2></label>
        <select id="loc" value={districtId} onChange={(e) => setDistrictId(e.target.value)} style={{ width: "100%" }}>
          <option value="">—</option>
          {[...districts].sort((a, b) => Number(b.is_pilot) - Number(a.is_pilot) || a.name_en.localeCompare(b.name_en)).map((l) => (
            <option key={l.location_id} value={l.location_id}>{localName(l, lang)}</option>
          ))}
        </select>
        {districtId && (
          <>
            <label htmlFor="div"><h2 style={{ marginTop: 12 }}>{t("chooseDivision")}</h2></label>
            <select id="div" value={divisionId} onChange={(e) => setDivisionId(e.target.value)} style={{ width: "100%" }}>
              <option value="">{t("wholeDistrict")}</option>
              {[...divisions].sort((a, b) => a.name_en.localeCompare(b.name_en)).map((l) => (
                <option key={l.location_id} value={l.location_id}>{localName(l, lang)}</option>
              ))}
            </select>
          </>
        )}
        <p className="muted">{t("districtNote")}</p>
      </div>

      {error && <p role="alert">{t("error")}</p>}

      {locId && (
        <div className="card">
          <h2>{t("weather")}</h2>
          {!forecast && !error && <p>{t("loading")}</p>}
          {forecast?.available === false && <p>{t("notAvailable")}</p>}
          {forecast?.available && (
            <>
              <div className="strip">
                {forecast.days.map((d) => (
                  <div key={d.date}>
                    <b>{new Date(d.date).toLocaleDateString(lang === "en" ? "en-GB" : lang, { weekday: "short" })}</b>
                    <div>{d.tmax_c?.toFixed(0) ?? "–"}°/{d.tmin_c?.toFixed(0) ?? "–"}°</div>
                    <div>{d.rain_mm?.toFixed(0) ?? "–"} mm</div>
                    <div className="muted">{d.rain_prob_pct ?? "–"}%</div>
                  </div>
                ))}
              </div>
              {forecast.hints.map((h, i) => (
                <div className="hint" key={i}>{t(`hint_${h.code}`)} ({h.date})</div>
              ))}
              <p className="muted">
                {t("asOf")} {forecast.as_of.slice(0, 10)} · {t("source")}: Open-Meteo
              </p>
            </>
          )}
        </div>
      )}

      {crops && (
        <div className="card">
          <h2>{t("crops")} – {t(`season_${crops.season_type}`)}</h2>
          <p className="muted">{t("noRanking")}</p>
          {crops.crops.map((c) => (
            <Link key={c.crop_id} href={`/crops/${c.crop_id}`} className="crop">
              <b>{localName(c, lang)}</b>{" "}
              <span className={`badge ${c.level}`}>{t(`level_${c.level}`)}</span>
              {c.reasons.map((r) => <div key={r} className="muted">{t(`reason_${r}`)}</div>)}
            </Link>
          ))}
          <p className="muted">{t("asOf")} {crops.as_of}</p>
        </div>
      )}
    </Shell>
  );
}
