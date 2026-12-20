/* Inline SVG illustrations and icons. No photographs are used so nothing here is a claim about real places. */
import type { ReactNode } from "react";

export function LogoMark() {
  return (
    <svg className="brand-mark" viewBox="0 0 40 40" aria-hidden="true">
      <circle cx="20" cy="20" r="20" fill="#398245" />
      <path d="M20 31V15" stroke="#fff" strokeWidth="2.4" strokeLinecap="round" />
      <path d="M20 21c-5 0-8-3-8-8 5 0 8 3 8 8Z" fill="#bde588" />
      <path d="M20 17c0-5 3-8 8-8 0 5-3 8-8 8Z" fill="#fff" />
      <path d="M20 26c4 0 7-2.5 7-7-4 0-7 2.5-7 7Z" fill="#bde588" />
    </svg>
  );
}

/** Rows of crops in a field (top right), under a deep-green curved edge, as on the reference design. */
export function HeroArt({ compact = false }: { compact?: boolean }) {
  const rows = Array.from({ length: 10 }, (_, i) => i);
  if (compact) {
    return (
      <svg className="hero-art" viewBox="0 0 1440 400" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
        <rect width="1440" height="400" fill="#357342" />
        <path d="M700 0 C 900 120 1100 260 1440 250 V0Z" fill="#3f8650" opacity=".55" />
        <path d="M900 0 C 1050 100 1200 190 1440 180 V0Z" fill="#9fcf7a" opacity=".35" />
        <path d="M0 400 C 400 380 1000 300 1440 330 V400Z" fill="#f5f9ed" opacity=".0" />
      </svg>
    );
  }
  return (
    <svg className="hero-art" viewBox="0 0 1440 700" preserveAspectRatio="xMidYMin slice" aria-hidden="true">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#7fbfe2" />
          <stop offset="1" stopColor="#d9efdc" />
        </linearGradient>
        <linearGradient id="field" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#6aa642" />
          <stop offset="1" stopColor="#2f6b2a" />
        </linearGradient>
      </defs>
      <rect width="1440" height="700" fill="url(#sky)" />
      <circle cx="1200" cy="86" r="52" fill="#fff6c9" opacity=".95" />
      <path d="M0 200 Q300 120 600 180 T1100 160 T1440 170 V500 H0Z" fill="#2f6f3b" />
      <path d="M0 250 Q500 200 1000 240 T1440 220 V600 H0Z" fill="url(#field)" />
      {rows.map((i) => {
        const y = 250 + i * 24;
        return (
          <path key={i} d={`M-20 ${y + 10} Q720 ${y - 14} 1460 ${y + 6}`} fill="none"
            stroke={i % 2 ? "#b4dc78" : "#86bb4f"} strokeWidth={2.5 + i * 0.8} opacity=".6" strokeLinecap="round" />
        );
      })}
      {/* translucent lime band + deep-green body */}
      <path d="M0 70 C 380 120 820 330 1440 330 V700 H0Z" fill="#a9d67f" opacity=".6" />
      <path d="M0 104 C 380 156 820 366 1440 364 V700 H0Z" fill="#357342" />
    </svg>
  );
}

type ArtKind = "recommended" | "possible" | "not_recommended" | "not_covered";
const PALETTE: Record<ArtKind, [string, string, string]> = {
  recommended: ["#bde588", "#6fae4f", "#2f6f3b"],
  possible: ["#f6dca0", "#d9a441", "#8a6a1f"],
  not_recommended: ["#f1c7c0", "#c9786b", "#8d3f36"],
  not_covered: ["#dde6d2", "#aebd9f", "#6e8160"],
};

/** Small abstract field illustration for crop cards, tinted by suitability. */
export function CardArt({ kind = "recommended", seed = 0 }: { kind?: ArtKind; seed?: number }) {
  const [a, b, c] = PALETTE[kind];
  const shift = (seed * 37) % 60;
  return (
    <div className="card-art" aria-hidden="true">
      <svg viewBox="0 0 400 150" preserveAspectRatio="none">
        <rect width="400" height="150" fill={a} />
        <circle cx={320 - shift} cy="38" r="20" fill="#fff" opacity=".6" />
        <path d={`M0 78 Q${100 + shift} 48 220 80 T400 66 V150 H0Z`} fill={b} />
        {[0, 1, 2, 3, 4].map((i) => (
          <path key={i} d={`M-10 ${96 + i * 14} Q200 ${78 + i * 14 - shift / 6} 410 ${96 + i * 14}`} stroke={c} strokeWidth="3" fill="none" opacity={0.35 + i * 0.1} />
        ))}
      </svg>
    </div>
  );
}

/** Large split illustration for the "how it works" block. */
export function TerraceArt() {
  return (
    <svg viewBox="0 0 600 450" role="img" aria-label="">
      <rect width="600" height="450" fill="#d9efdc" />
      <circle cx="470" cy="90" r="46" fill="#fff6c9" />
      <path d="M0 210 Q150 130 300 190 T600 160 V450 H0Z" fill="#2f6f3b" />
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <path key={i} d={`M0 ${230 + i * 32} Q300 ${190 + i * 32 - i * 4} 600 ${230 + i * 32}`}
          fill="none" stroke={i % 2 ? "#bde588" : "#8fc45a"} strokeWidth={10 + i * 2} strokeLinecap="round" opacity=".9" />
      ))}
      <path d="M300 330 v-80" stroke="#fff" strokeWidth="5" strokeLinecap="round" />
      <path d="M300 280c-30 0-48-18-48-48 30 0 48 18 48 48Z" fill="#fff" />
      <path d="M300 258c0-30 18-48 48-48 0 30-18 48-48 48Z" fill="#bde588" />
    </svg>
  );
}

const stroke = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round", strokeLinejoin: "round" } as const;
function Icon({ children, className }: { children: ReactNode; className?: string }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true" className={className} {...stroke}>{children}</svg>;
}
export const ArrowRight = () => <Icon><path d="M5 12h14M13 6l6 6-6 6" /></Icon>;
export const ArrowLeft = () => <Icon><path d="M19 12H5M11 6l-6 6 6 6" /></Icon>;
export const MenuIcon = () => <Icon><path d="M4 7h16M4 12h16M4 17h16" /></Icon>;
export const CloseIcon = () => <Icon><path d="M6 6l12 12M18 6 6 18" /></Icon>;
export const InfoIcon = () => <Icon><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></Icon>;
export const WarnIcon = () => <Icon><path d="M12 3 2 20h20L12 3Z" /><path d="M12 10v4M12 17h.01" /></Icon>;
export const PinIcon = () => <Icon><path d="M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11Z" /><circle cx="12" cy="10" r="2.5" /></Icon>;

export function WeatherIcon({ rain, hot }: { rain: number | null; hot: boolean }) {
  const r = rain ?? 0;
  if (r >= 10) {
    return (
      <svg viewBox="0 0 48 48" aria-hidden="true">
        <path d="M14 28a8 8 0 0 1 1-16 10 10 0 0 1 19 3 7 7 0 0 1-1 13H14Z" fill="#8aa6b8" />
        <path d="M17 34l-3 7M26 34l-3 7M35 34l-3 7" stroke="#4e9bd0" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  }
  if (r >= 2) {
    return (
      <svg viewBox="0 0 48 48" aria-hidden="true">
        <circle cx="18" cy="16" r="7" fill="#f5b942" />
        <path d="M14 30a7 7 0 0 1 1-14 9 9 0 0 1 17 3 6 6 0 0 1-1 11H14Z" fill="#c9d6de" />
        <path d="M20 36l-2 5M29 36l-2 5" stroke="#4e9bd0" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 48 48" aria-hidden="true">
      <circle cx="24" cy="24" r={hot ? 10 : 9} fill={hot ? "#f08a24" : "#f5b942"} />
      <g stroke={hot ? "#f08a24" : "#f5b942"} strokeWidth="3" strokeLinecap="round">
        <path d="M24 6v5M24 37v5M6 24h5M37 24h5M11.3 11.3l3.5 3.5M33.2 33.2l3.5 3.5M11.3 36.7l3.5-3.5M33.2 14.8l3.5-3.5" />
      </g>
    </svg>
  );
}
