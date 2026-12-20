"use client";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { storage } from "@/lib/storage";
import en from "@/messages/en.json";
import si from "@/messages/si.json";
import ta from "@/messages/ta.json";

export type Lang = "en" | "si" | "ta";
type Messages = typeof en;
const all: Record<Lang, Messages> = { en, si, ta };

type Ctx = { lang: Lang; setLang: (l: Lang) => void; t: (k: string) => string };
const I18nContext = createContext<Ctx | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>("en");
  useEffect(() => {
    const saved = storage.get("lang");
    if (saved === "si" || saved === "ta" || saved === "en") setLang(saved);
  }, []);
  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);
  const choose = (l: Lang) => {
    setLang(l); // state first: remembering the choice is best-effort
    storage.set("lang", l);
  };
  // Unknown keys fall back to English, then to the key itself (visible in dev so gaps are noticed).
  const t = (k: string) => (all[lang] as Record<string, string>)[k] ?? (all.en as Record<string, string>)[k] ?? k;
  return <I18nContext.Provider value={{ lang, setLang: choose, t }}>{children}</I18nContext.Provider>;
}

export function useI18n(): Ctx {
  const c = useContext(I18nContext);
  if (!c) throw new Error("useI18n outside I18nProvider");
  return c;
}

export function localName(o: { name_en: string; name_si?: string | null; name_ta?: string | null }, lang: Lang): string {
  return (lang === "si" ? o.name_si : lang === "ta" ? o.name_ta : o.name_en) || o.name_en;
}
