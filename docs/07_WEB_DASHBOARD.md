# 07 — Web Dashboard (Next.js PWA)

> One codebase serves: the public farmer app (mobile-first PWA), the Android app (wrapped by Capacitor — `docs/08`), and the admin console (`/admin`).

## 1. Users and constraints
- Farmers across Sri Lanka, many on **low-end Android phones**, patchy 3G/4G, prepaid data. Varied reading and digital skills. Sinhala or Tamil first.
- Secondary: Agriculture Instructors / extension officers (may enter data for farmers), researchers, admins.

Design rules:
- Mobile-first (360 px width baseline). Large tap targets (≥ 48 px). Body text ≥ 16 px.
- **Icons + colour + few words.** Traffic-light (green/amber/red) always paired with an icon and a word (colour-blind safe).
- Every number: unit + "as of" date + ⓘ source button.
- First load < 200 KB JS (gzip) on the home route; images lazy; system fonts + subsetted Noto Sinhala/Tamil.
- Works offline with the last loaded data (service worker + IndexedDB), with an "offline — showing data from <time>" banner.
- Accessibility: WCAG 2.1 AA; screen-reader labels in all languages.

## 2. Tech
Next.js (App Router, TypeScript strict), Tailwind CSS, next-intl (si/ta/en, default by browser, switch anytime), TanStack Query (cache + offline persistence), Workbox/next-pwa service worker, Dexie (IndexedDB) for the offline report queue, Leaflet + OSM tiles (only on the location picker), ECharts or Recharts for charts, generated OpenAPI client.

## 3. Screens

### 3.1 Onboarding (first run, 3 steps, skippable)
1. Language: සිංහල / தமிழ் / English (big buttons).
2. Location: "Use my location" (GPS → `/locations/nearest`, coordinate not stored) **or** pick District → DS division (searchable in all scripts), optional GN division.
3. Crops I grow / am interested in (multi-select with crop icons). Optional.

### 3.2 Home ("Today")
- Header: location name, change button, language switch.
- **Weather card**: today + 7-day strip (icon, rain mm & probability, max/min temp). Farming hint line (e.g. "Heavy rain Thu–Fri: avoid applying urea before rain").
- **Alerts banner** (if any): official warnings first, labelled with issuer (Met Dept / DMC).
- **This season card**: season name & dates; rain so far vs normal (bar); 3–6 suitable crops as chips with risk icon. "See all crops" →.
- **My crops**: for each followed crop: next action (e.g. "Top dressing due in ~5 days"), price trend arrow.
- **Prices snapshot**: latest market prices for followed crops at nearest economic centre.
- Data freshness footer.

### 3.3 Crops (this season)
- List of crops: suitability class, risk level, sowing window status, yield range (if model live), profit range. **Default sort: suitability class then alphabetical** — never sorted by profit.
- Crowding badge: "More land than usual planned this season" when applicable.
- Filter: show only recommended / include possible.

### 3.4 Crop detail
Tabs:
1. **Overview**: why suitable/risky (reason sentences), sowing window, duration, water needs, yield range (district history chart + this season's estimate band), events in area.
2. **Fertilizer**: inputs: irrigation type, variety age class, optional soil test P & K (with "what is this?" help), farm size → schedule table (timing, fertilizer, kg per acre and for their farm). Source line with publication. "Ask your AI officer" when no verified data. Safety tips (don't apply before heavy rain etc. — only DOA-backed text).
3. **Money**: cost/acre (with "based on DOA survey YYYY, adjusted to MMM YYYY"), revenue & profit **range** bar (p10–p50–p90), break-even yield and price, price seasonality chart for the harvest month at the relevant market, farm-gate note.
4. **Calendar**: season timeline with sowing, fertilizer, expected harvest; can add to "My crops" for reminders.

### 3.5 Weather
- 7–14 day forecast detail, hourly rain for next 48 h, season progress vs normal, past seasons comparison (this season vs last 5), monthly climate normals for the location.

### 3.6 Prices
- Commodity selector; markets; daily chart with historical band; table of latest prices; community (farmer-reported) prices where k ≥ 5, clearly labelled.

### 3.7 Record (farmer reports — requires sign-in + consent; see docs/09)
- "I planted" form: crop, variety, area (acres), date. (≤ 6 fields)
- "I harvested" form: date, quantity (kg / bushels / bags with conversion), quality optional.
- "I sold" form: quantity, price per kg (or per bag → converted), buyer type, date.
- "Costs" (optional): fertilizer, labour, machinery, seed, chemicals.
- Works offline: saved to queue, synced later; shows pending count.
- After submitting: "Thanks — here is what farmers near you got for <crop> this week" (only if k ≥ 5) — the give-back.

### 3.8 My farm record
- Per season: what was planted, costs, income, profit; simple charts; export CSV/PDF; delete entries.

### 3.9 Settings & privacy
- Language, location, followed crops, notifications (weather alerts, fertilizer reminders, price changes), consent status with withdraw buttons, download my data, delete account, about/data sources, disclaimer.

### 3.10 Admin console (`/admin`, role-protected, desktop-first)
- Pipeline runs & freshness dashboard (green/red per source).
- Data QA: failed checks, flagged values, estimated-value share per table.
- Event review queue (approve/reject/edit LLM-extracted events with source links).
- Flagged farmer reports review.
- Seasonal outlook entry form.
- Models: candidates vs live metrics, promote/rollback buttons (with confirmation).
- Fertilizer table viewer with verification status.
- Usage analytics (privacy-preserving, aggregated).

## 4. Content & translation
- All strings in `web/messages/{si,ta,en}.json`. Reason codes and hints in a shared `i18n/reason_codes` file used by API & web.
- Agricultural terminology translated and **reviewed by native speakers with farming background**; keep a glossary (`web/messages/glossary.csv`) — e.g. Maha/Yala, TSP, MOP, top dressing, AEZ.
- Numbers: use Western digits (common in Sri Lanka); dates in local format; currency "Rs."
- Disclaimer (all languages): "This is guidance based on official data and models. Please confirm with your Agriculture Instructor / Agrarian Service Centre."

## 5. Performance & offline
- Route-level code splitting; charts loaded lazily.
- Service worker caches: app shell, last `/summary`, crop detail pages visited, fonts.
- TanStack Query persisted to IndexedDB; stale-while-revalidate.
- Report queue in Dexie; background sync when online; idempotent `client_id`.

## 6. Testing
- Unit: Vitest + Testing Library. E2E: Playwright on a throttled "Slow 3G" profile and 360×640 viewport, in all three languages.
- Lighthouse CI: Performance ≥ 85 (mobile), Accessibility ≥ 95, PWA installable.
- Visual check that Sinhala/Tamil text doesn't overflow buttons (longer than English).

## 7. Layout
```
web/
├── app/[locale]/(farmer)/  page.tsx (home), crops/, crops/[cropId]/, weather/, prices/, record/, records/, settings/
├── app/[locale]/onboarding/
├── app/admin/
├── components/ (WeatherStrip, RiskBadge, RangeBar, SourceInfo, AsOf, CropChip, OfflineBanner, …)
├── lib/api (generated client), lib/offline (dexie queue), lib/units
├── messages/ (si.json, ta.json, en.json, glossary.csv)
└── public/ (icons, crop icons, manifest.webmanifest)
```
