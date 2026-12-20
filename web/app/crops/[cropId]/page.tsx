"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { ArrowLeft, HeroArt, InfoIcon } from "@/components/art";
import { api, type CropRow, type Fertilizer } from "@/lib/api";
import { CROP_PHOTOS, PHOTO } from "@/lib/photos";
import { localName, useI18n } from "@/lib/i18n";

export default function CropDetail({ params }: { params: Promise<{ cropId: string }> }) {
  const { cropId } = use(params);
  const { lang, t } = useI18n();
  const [fert, setFert] = useState<Fertilizer | null>(null);
  const [crop, setCrop] = useState<CropRow | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const loc = localStorage.getItem("location") ?? "";
    api.fertilizer(cropId, loc).then(setFert).catch(() => setError(true));
    if (loc) api.crops(loc).then((r) => setCrop(r.crops.find((c) => c.crop_id === cropId) ?? null)).catch(() => undefined);
  }, [cropId]);

  const name = crop ? localName(crop, lang) : cropId.replace(/[_-]/g, " ").replace(/^./, (c) => c.toUpperCase());
  const metrics: [string, string][] = [
    ["costLabel", "na"], ["incomeLabel", "na"], ["breakEvenLabel", "na"], ["priceLabel", "na"],
  ];

  return (
    <Shell>
      <section className="hero hero-compact">
        <HeroArt compact photo={CROP_PHOTOS[cropId] ?? PHOTO.hills} />
        <div className="container hero-in">
          <Link href="/#season" className="crumb"><span style={{ width: 18, height: 18, display: "block" }}><ArrowLeft /></span>{t("backHome")}</Link>
          <p className="eyebrow">{t("cropEyebrow")}</p>
          <h1 className="display">{name}</h1>
        </div>
      </section>

      <div className="container" style={{ paddingTop: 48, paddingBottom: 96 }}>
        <section className="panel" id="fertilizer">
          <h2>{t("fertilizer")}</h2>
          <p className="sub">{t("fertIntro")}</p>
          {error && <p role="alert" className="notice">{t("error")}</p>}
          {!fert && !error && <div className="skeleton" style={{ height: 160 }} aria-busy="true" />}
          {fert?.available === false && (
            <div className="callout"><span style={{ width: 24, height: 24, display: "block" }}><InfoIcon /></span><p>{t(fert.message_code)}</p></div>
          )}
          {fert?.available && (
            <>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>{t("timing")}</th><th>{t("fertilizer")}</th><th>{t("kgPerAcre")}</th></tr></thead>
                  <tbody>
                    {fert.rows.map((r, i) => (
                      <tr key={i}><td>{r.application_timing}</td><td>{r.fertilizer}</td><td>{r.amount_kg_per_acre}</td></tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="meta">{t("source")}: {fert.sources.join(", ")}</p>
            </>
          )}
        </section>

        <section className="panel" id="money">
          <h2>{t("money")}</h2>
          <p className="sub">{t("moneyLead")}</p>
          <div className="money-grid">
            {metrics.map(([k, v]) => (
              <div className="metric" key={k}><div className="k">{t(k)}</div><div className="v">{t(v)}</div></div>
            ))}
          </div>
          <p className="meta">{t("moneyUnavailable")} {t("priceNote")}</p>
        </section>

        <div className="callout" style={{ marginTop: 24 }}>
          <span style={{ width: 24, height: 24, display: "block" }}><InfoIcon /></span>
          <p>{t("disclaimer")}</p>
        </div>
      </div>
    </Shell>
  );
}
