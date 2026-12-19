"use client";
import type { ReactNode } from "react";
import { useI18n, type Lang } from "@/lib/i18n";

const LANGS: { code: Lang; label: string }[] = [
  { code: "si", label: "සිං" },
  { code: "ta", label: "த" },
  { code: "en", label: "EN" },
];

export function Shell({ children }: { children: ReactNode }) {
  const { lang, setLang, t } = useI18n();
  return (
    <main>
      <header>
        <h1>{t("appName")}</h1>
        <div className="langs" role="group" aria-label={t("language")}>
          {LANGS.map((l) => (
            <button key={l.code} className={`lang ${lang === l.code ? "active" : ""}`} onClick={() => setLang(l.code)}
              aria-pressed={lang === l.code}>{l.label}</button>
          ))}
        </div>
      </header>
      {children}
      <p className="disclaimer">{t("disclaimer")}</p>
    </main>
  );
}
