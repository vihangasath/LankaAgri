"use client";
import Link from "next/link";
import { Shell } from "@/components/Shell";
import { HeroArt } from "@/components/art";
import { PHOTO } from "@/lib/photos";
import { useI18n } from "@/lib/i18n";

export default function NotFound() {
  const { t } = useI18n();
  return (
    <Shell>
      <section className="hero hero-compact">
        <HeroArt compact photo={PHOTO.hills} />
        <div className="container hero-in" style={{ paddingBottom: 120 }}>
          <h1 className="display">{t("notFoundTitle")}</h1>
          <p className="hero-lead">{t("notFoundText")}</p>
          <div className="hero-actions"><Link className="btn btn-light" href="/">{t("navHome")}</Link></div>
        </div>
      </section>
    </Shell>
  );
}
