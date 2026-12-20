"use client";
import { useState, type FormEvent } from "react";
import { Shell } from "@/components/Shell";
import { HeroArt, InfoIcon } from "@/components/art";
import { PHOTO } from "@/lib/photos";
import { useI18n } from "@/lib/i18n";

const CROPS = ["paddy", "maize", "big_onion", "green_chilli", "beans"];

export default function Reports() {
  const { t } = useI18n();
  const [consent, setConsent] = useState(false); // gate for the submit button once the reporting API is live
  const onSubmit = (e: FormEvent) => e.preventDefault(); // Reporting API is not live yet; nothing is stored.

  return (
    <Shell>
      <section className="hero hero-compact">
        <HeroArt compact photo={PHOTO.tea} />
        <div className="container hero-in">
          <p className="eyebrow">{t("labelReports")}</p>
          <h1 className="display">{t("reportsTitle")}</h1>
          <p className="hero-lead">{t("reportsLead")}</p>
        </div>
      </section>

      <div className="container" style={{ paddingTop: 48, paddingBottom: 96 }}>
        <div className="callout" style={{ marginBottom: 24 }}>
          <span style={{ width: 24, height: 24, display: "block" }}><InfoIcon /></span>
          <p>{t("reportsSoon")}</p>
        </div>
        <form className="panel form" onSubmit={onSubmit} aria-describedby="consent">
          <div className="field">
            <label htmlFor="r-crop">{t("fCrop")}</label>
            <select id="r-crop" className="select" defaultValue="">
              <option value="">{t("chooseCrop")}</option>
              {CROPS.map((c) => <option key={c} value={c}>{t(`crop_${c}`)}</option>)}
            </select>
          </div>
          <div className="field">
            <label htmlFor="r-date">{t("fDate")}</label>
            <input id="r-date" type="date" className="input" />
          </div>
          <div className="field full">
            <label id="r-action">{t("fAction")}</label>
            <div className="seg" role="radiogroup" aria-labelledby="r-action">
              {([["planted", "fPlanted"], ["harvested", "fHarvested"], ["sold", "fSold"]] as const).map(([v, k], i) => (
                <label key={v}><input type="radio" name="action" value={v} defaultChecked={i === 0} /><span>{t(k)}</span></label>
              ))}
            </div>
          </div>
          <div className="field">
            <label htmlFor="r-area">{t("fArea")}</label>
            <input id="r-area" type="number" min="0" step="0.1" inputMode="decimal" className="input" />
          </div>
          <div className="field">
            <label htmlFor="r-qty">{t("fQty")}</label>
            <input id="r-qty" type="number" min="0" step="1" inputMode="numeric" className="input" />
          </div>
          <div className="field full">
            <label htmlFor="r-price">{t("fPrice")}</label>
            <input id="r-price" type="number" min="0" step="0.5" inputMode="decimal" className="input" />
          </div>
          <div className="consent full" id="consent">
            <h3>{t("consentTitle")}</h3>
            <p>{t("consentText")}</p>
            <p className="meta">{t("consentDraft")}</p>
            <label className="check">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
              <span>{t("consentCheck")}</span>
            </label>
          </div>
          <div className="full">
            <button type="submit" className="btn btn-primary" disabled>{t("submit")}</button>
          </div>
        </form>
      </div>
    </Shell>
  );
}
