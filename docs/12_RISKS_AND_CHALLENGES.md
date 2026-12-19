# 12 — Risks and Challenges (with mitigations)

> Keep this register updated. Each item: challenge → mitigation → where it's specified.

## 1. Data

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| D1 | Data scattered across agencies, much of it in PDFs | One parser per source & layout era, cached raw files, tests on real samples; hand-enter small critical tables with two-person verification | 03, 02 §G |
| D2 | Different granularities (grid, AEZ, district, DS) | Location table maps every DS division to district, AEZ, grid cells; everything joins through it | 02 §B, 04 |
| D3 | Inconsistent names, units, season labels | Alias tables, SI units internally, standard season IDs; unmapped names fail validation | 02 §B3, C2 |
| D4 | Station weather gaps & errors | Complete gridded base (CHIRPS, ERA5-Land); stations for bias correction & validation; flags on every filled value | 02 §A |
| D5 | Stale data (costs years old; stats published late) | Component/CCPI adjustment; "as of" dates; retrain with latest published labels | 02 §E2, 10 |
| D6 | Access restrictions & site terms | Formal requests in Phase 0; polite scraping; stop and record when forbidden | 01 §I, CLAUDE.md |
| D7 | AEZ map may only exist as image | Request shapefile; else georeference & digitise with checks; boundary note in UI | 02 §B2 |
| D8 | No DS-level yields | District-trained model applied with local weather; honest UI wording; farmer reports later | 05 L2, L5 |
| D9 | Missing values tempting to "fill in" | Documented methods only, hold-out tested, flagged, never used as labels; news gives events, not numbers | 02 §0, §F |
| D10 | Government website layouts change | Row-count/schema checks, alerts, last-good-data fallback, seasonal maintenance hours | 10 §3, §5 |

## 2. Modelling

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| M1 | Small labelled dataset | Simple models, strong baselines, model only goes live if it beats them | 05 L2 |
| M2 | Leakage from random splits | Rolling-origin by season + leave-one-district-out | 05 L2 |
| M3 | Future season weather unknown | Dry/normal/wet scenarios weighted by seasonal outlook / ENSO; update during season | 05 L2 |
| M4 | Climate change (non-stationarity) | Recent-season weighting, detrending, retrain every season, drift monitoring | 05, 10 |
| M5 | Non-weather shocks (e.g. 2021–22 fertilizer import ban, economic crisis) | `reference/shocks.csv`, test exclusion vs flag | 05 L2 |
| M6 | Black-box distrust | SHAP → plain reason sentences in si/ta/en | 05 L2 |
| M7 | Price forecasting unreliable | Descriptive seasonal bands only; forecasting only if it beats baseline by ≥ 15 % | 05 L3 |

## 3. Advice safety & trust

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| A1 | Wrong advice harms livelihoods | Official DOA rules first, model as risk adjuster, sources shown, advisor review, disclaimer, confidence/ranges | CLAUDE.md §3, 05 |
| A2 | Herding (everyone plants the "best" crop → price crash) | No single best crop, no profit-sorting, ranges, crowding indicator from planned extents | 05 L4, 07 §3.3 |
| A3 | Market vs farm-gate price confusion | Clear labels; farm-gate estimates flagged; community farm-gate prices later | 02 §E1 |
| A4 | Fertilizer misinformation | Only verified DOA rows; otherwise "ask your officer" | 02 §G |
| A5 | Liability/expectations | Disclaimer on every advice screen; "guidance, confirm locally" | 07 §4 |

## 4. Users & adoption

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| U1 | Language (Sinhala/Tamil) | i18n from day one; native-speaker review; glossary | 07 §4 |
| U2 | Varied literacy & digital skills | Icons, colour + word, minimal text, large targets; later voice/WhatsApp | 07 §1 |
| U3 | Low-end phones, weak/expensive data | PWA < 200 KB JS, offline cache, low-data mode | 07 §5, 08 |
| U4 | Adoption depends on trusted people | Agrarian Service Centres, extension officers, field tests | 11 Phase 5–6 |
| U5 | Local units & variety names | Acres, bushels, bags; local variety lists | CLAUDE.md §3 |

## 5. Farmer data & privacy

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| P1 | PDPA obligations from 1 Jan 2027 | Consent, minimisation, separation, DPIA, rights endpoints, legal review | 09 §1–2 |
| P2 | Cold start | App useful without reports; give-back on submission | 09 §7 |
| P3 | Bad/fake entries | Validation, outlier detection, reliability scores, medians, k ≥ 5 | 09 §4–5 |
| P4 | Manipulation by traders | Verification, rate limits, review of sudden moves | 09 §5 |
| P5 | Sampling bias | Track & weight by district/farm type; officer mode; more channels | 09 §6 |
| P6 | Farmer distrust (tax/government) | Clear, honest messaging; anonymous aggregates; no selling | 09 §2 |

## 6. Operations & project

| # | Challenge | Mitigation | Spec |
|---|---|---|---|
| O1 | Keeping data fresh | Scheduled jobs per cadence; freshness badges | 10 §1 |
| O2 | Seasonal model refresh | Automated retrain + promotion gate + report + rollback | 10 §2 |
| O3 | Hosting cost at scale | Precompute per DS division; caching; free tiers early | 06 §3 |
| O4 | Licences (Open-Meteo non-commercial, Copernicus attribution) | Attribution in app; paid plan if commercial | 01 |
| O5 | Scope creep | Pilot 5 crops × 3 districts; phase gates | 11 |
| O6 | Missing agronomy expertise | Advisor from Phase 0; sign-off gates | 11 |
| O7 | Long-term funding | Partnerships, grants, low-cost architecture | 11 Phase 6 |
| O8 | Costs needing approval (SMS OTP, Play Store, WhatsApp, paid APIs) | Claude must ask the human before incurring any cost | CLAUDE.md §3 |
