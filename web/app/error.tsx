"use client";
import { Shell } from "@/components/Shell";
import { HeroArt } from "@/components/art";
import { PHOTO } from "@/lib/photos";
import { useI18n } from "@/lib/i18n";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  const { t } = useI18n();
  return (
    <Shell>
      <section className="hero hero-compact">
        <HeroArt compact photo={PHOTO.hills} />
        <div className="container hero-in" style={{ paddingBottom: 120 }}>
          <h1 className="display">{t("errorTitle")}</h1>
          <p className="hero-lead">{t("error")}</p>
          <div className="hero-actions"><button className="btn btn-light" onClick={reset}>{t("retry")}</button></div>
        </div>
      </section>
    </Shell>
  );
}
