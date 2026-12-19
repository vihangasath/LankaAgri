"use client";
import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Shell } from "@/components/Shell";
import { api, type Fertilizer } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function CropDetail({ params }: { params: Promise<{ cropId: string }> }) {
  const { cropId } = use(params);
  const { t } = useI18n();
  const [fert, setFert] = useState<Fertilizer | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    const loc = localStorage.getItem("location") ?? "";
    api.fertilizer(cropId, loc).then(setFert).catch(() => setError(true));
  }, [cropId]);

  return (
    <Shell>
      <p><Link href="/">← {t("back")}</Link></p>
      <div className="card">
        <h2>{t("fertilizer")}</h2>
        <p className="muted">{t("fertIntro")}</p>
        {error && <p role="alert">{t("error")}</p>}
        {!fert && !error && <p>{t("loading")}</p>}
        {fert?.available === false && <p>{t(fert.message_code)}</p>}
        {fert?.available && (
          <>
            <table>
              <thead><tr><th>{t("timing")}</th><th>{t("fertilizer")}</th><th>{t("kgPerAcre")}</th></tr></thead>
              <tbody>
                {fert.rows.map((r, i) => (
                  <tr key={i}><td>{r.application_timing}</td><td>{r.fertilizer}</td><td>{r.amount_kg_per_acre}</td></tr>
                ))}
              </tbody>
            </table>
            <p className="muted">{t("source")}: {fert.sources.join(", ")}</p>
          </>
        )}
      </div>
      <div className="card">
        <h2>{t("money")}</h2>
        <p>{t("moneyUnavailable")}</p>
      </div>
    </Shell>
  );
}
