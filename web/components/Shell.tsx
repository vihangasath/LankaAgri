"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, type ReactNode } from "react";
import { useI18n, type Lang } from "@/lib/i18n";
import { CloseIcon, LogoMark, MenuIcon } from "@/components/art";

const LANGS: { code: Lang; label: string; name: string }[] = [
  { code: "si", label: "සිං", name: "සිංහල" },
  { code: "ta", label: "த", name: "தமிழ்" },
  { code: "en", label: "EN", name: "English" },
];

export function Shell({ children }: { children: ReactNode }) {
  const { lang, setLang, t } = useI18n();
  const path = usePathname();
  const [open, setOpen] = useState(false);
  const links = [
    { href: "/", label: t("navHome"), current: path === "/" },
    { href: "/#now", label: t("navNow") },
    { href: "/#season", label: t("navSeason") },
    { href: "/#tools", label: t("navMoney") },
    { href: "/reports", label: t("navReports"), current: path === "/reports" },
  ];
  return (
    <>
      <a className="skip" href="#content">{t("skip")}</a>
      <header className="header">
        <div className="header-in">
          <Link href="/" className="brand" onClick={() => setOpen(false)}>
            <LogoMark />
            <span className="brand-name" lang="si">ගොවි මිතුරු</span>
          </Link>
          <nav className="nav" aria-label="Main">
            {links.map((l) => (
              <Link key={l.href} href={l.href} aria-current={l.current ? "page" : undefined}>{l.label}</Link>
            ))}
          </nav>
          <div className="header-tools">
            <div className="langs" role="group" aria-label={t("language")}>
              {LANGS.map((l) => (
                <button key={l.code} type="button" className={`lang ${lang === l.code ? "active" : ""}`}
                  onClick={() => setLang(l.code)} aria-pressed={lang === l.code} aria-label={l.name} title={l.name}>
                  {l.label}
                </button>
              ))}
            </div>
            <button type="button" className="menu-btn" aria-expanded={open} aria-controls="mobile-nav"
              aria-label={open ? t("closeMenu") : t("openMenu")} onClick={() => setOpen(!open)}>
              <span style={{ width: 24, height: 24, display: "block" }}>{open ? <CloseIcon /> : <MenuIcon />}</span>
            </button>
          </div>
        </div>
        <nav id="mobile-nav" className={`mobile-nav ${open ? "open" : ""}`} aria-label="Mobile">
          {links.map((l) => (
            <Link key={l.href} href={l.href} onClick={() => setOpen(false)}>{l.label}</Link>
          ))}
        </nav>
      </header>

      <div className="page">
        <main id="content">{children}</main>
      </div>

      <footer className="footer">
        <div className="container">
          <div className="footer-grid">
            <div>
              <Link href="/" className="brand"><LogoMark /><span className="brand-name" lang="si">ගොවි මිතුරු</span></Link>
              <p className="footer-tag">{t("footerTagline")}</p>
            </div>
            <div>
              <h4>{t("footerAdvice")}</h4>
              <ul>
                <li><Link href="/#now">{t("navNow")}</Link></li>
                <li><Link href="/#season">{t("navSeason")}</Link></li>
                <li><Link href="/#tools">{t("navMoney")}</Link></li>
                <li><Link href="/reports">{t("navReports")}</Link></li>
              </ul>
            </div>
            <div>
              <h4>{t("footerData")}</h4>
              <ul>
                <li><Link href="/reports#consent">{t("footerPrivacy")}</Link></li>
                <li>{t("footerContact")}</li>
                <li>{t("footerGov")}</li>
              </ul>
            </div>
          </div>
          <div className="disclaimer">
            <strong>{t("disclaimer")}</strong>
            <span>{t("rights")}</span>
            <span>
              {t("photoCredits")}{" "}
              <a href="https://commons.wikimedia.org/wiki/File:Paddy_field_in_Sammanthurai,_Ampara,_Sri_Lanka.JPG" target="_blank" rel="noopener noreferrer">Anton Croos (CC BY-SA 3.0)</a>,{" "}
              <a href="https://commons.wikimedia.org/wiki/File:Onion_farm_is_ready_for_harvest.jpg" target="_blank" rel="noopener noreferrer">Theepan1410 (CC BY-SA 4.0)</a>,{" "}
              <a href="https://commons.wikimedia.org/wiki/File:Sri_Lanka_Kandy_Market.jpg" target="_blank" rel="noopener noreferrer">Angelo Juan Ramos (CC BY 2.0)</a> · Wikimedia Commons
            </span>
            <span>© {new Date().getFullYear()} {t("appName")}</span>
          </div>
        </div>
      </footer>
    </>
  );
}
