# 09 — Farmer-Reported Data and Privacy

> Farmers record what they planted, harvested and sold. They get a personal farm record and community price info back; the project gets farm-level data that official statistics don't have (farm-gate prices, village-level yields, real planting dates, real input use).

## 1. Legal basis (Sri Lanka)

- **Personal Data Protection Act No. 9 of 2022, as amended by Act No. 22 of 2025.** Gazette No. 2498/16 (22 July 2026) brought Part I (processing of personal data) and Part III (controllers & processors) into force on **1 January 2027**. Regulator: Data Protection Authority of Sri Lanka (https://www.dpa.gov.lk).
- This project is a **controller** of farmer personal data (phone, location, farm & income data). Hosting/SMS vendors are **processors** → need written processing terms.
- A **Data Protection Impact Assessment (DPIA)** is required before high-risk processing — treat income/farm data from many people as high-risk and do a DPIA before launch.
- If data is stored outside Sri Lanka (e.g. Supabase/Vercel regions abroad), check the Act's cross-border transfer conditions.
- **Get a lawyer to review** the consent text, privacy policy, DPIA and vendor terms before collecting real data. (Claude: do not present legal conclusions as final; draft documents and flag for legal review.)

## 2. Privacy design rules

| Rule | Implementation |
|---|---|
| Data minimisation | No names required. Location at DS / GN division only; GPS used once to look up the division, never stored. No NIC numbers. |
| Separation | Phone number in `app.user_contacts` (encrypted with pgcrypto/KMS, separate role). Farm data keyed by random `user_id`. |
| Purpose limitation | Consent purposes: `farm_record` (required to save reports), `aggregate_research` (use in anonymous statistics & models), `notifications`. Each separately toggleable. |
| Consent | Plain-language, in si/ta/en, shown before first report; versioned; stored in `app.consents`; withdraw anytime. |
| Aggregation threshold | Any published farmer-derived number requires **k ≥ 5 distinct reporters**; DS-level only if k ≥ 5 there, else roll up to AEZ/district. |
| Access control | RLS: users see only their own reports. Public API reads only `app.report_aggregates`. |
| Retention | Raw reports kept while account active; deleted within 30 days of account deletion. Aggregates (anonymous) kept. |
| Rights | View/export (`/v1/me/export`), correct (edit), delete (`DELETE /v1/me`), withdraw consent. |
| Security | TLS, encrypted at rest, least-privilege DB roles, audit log for admin access to raw reports, no personal data in logs, breach response plan (notify DPA/users as the Act requires). |
| No selling | Stated in privacy policy. Any data sharing with partners (DOA, universities) only as aggregates, under written agreement. |
| Trust messaging | "Your data is not shared with tax authorities or sold. It is used anonymously to show fair prices to farmers." (Only say this if it is true and contractually guaranteed.) |

## 3. What farmers report (keep each form under 1 minute)

| Event | Fields |
|---|---|
| Planted | crop, variety (list + "other"), area (acres/perches), planting date, irrigation type |
| Harvested | date, quantity (kg / bushels / bags + bag size), optional quality grade |
| Sold | date, quantity, price (per kg / per bushel / per bag → normalised to Rs/kg), buyer type (collector, economic centre, mill, Paddy Marketing Board, direct, other) |
| Costs (optional) | fertilizer (type & kg & Rs), labour (days & Rs), machinery (Rs), seed (Rs), chemicals (Rs) |
| Problems (optional) | pest/disease/flood/drought checkbox + photo (photos stored without EXIF location) |

## 4. Data quality

1. **Input-time validation**: dropdowns, unit pickers, numeric ranges per crop (e.g. paddy yield 500–3,500 kg/acre; prices within 0.2×–5× the latest market price), date sanity (harvest after planting, duration within crop range ± 30 %).
2. **Unit normalisation** with stored conversion factors (bushel, bag sizes).
3. **Outlier detection** nightly: robust z-score (median/MAD) per crop × district × season; |z| > 3.5 → `flagged`, excluded from aggregates until reviewed.
4. **Reporter reliability score** (0–1): starts at 0.5; up when reports are consistent with peers and official data; down when flagged; verified phone required. Aggregates are reliability-weighted medians.
5. **Cross-checks**: farmer price medians vs CBSL/HARTI wholesale (farm-gate should normally be below wholesale); yields vs DCS district averages — persistent large gaps are investigated, not auto-corrected.
6. **Officer-assisted entries** tagged `entry_channel='officer'` with officer ID; can carry higher initial reliability.

## 5. Anti-manipulation
- Phone OTP verification; one account per phone; device fingerprint signals (privacy-preserving) to spot mass accounts.
- Rate limits: max N sale reports per user per day.
- Medians, k ≥ 5, and reliability weighting so a few fake reports can't move a published price.
- Sudden shifts in community price (> 30 % in a day with few new reporters) are held for review.
- Admin review queue for flagged reports and suspicious clusters.

## 6. Sampling bias & mitigation
- Smartphone users skew younger/better-off and towards some districts. Track reporter counts by district, farm size and irrigation type.
- Weight aggregates to match DCS district extents when used in models.
- Partner with Agrarian Service Centres & farmer organisations to recruit diverse users; officer mode for farmers without smartphones; later WhatsApp/SMS reporting.

## 7. Cold start & incentives
- App is fully useful without reporting (official data first).
- Give-back on every submission: community price for their crop nearby (when k ≥ 5), personal profit summary.
- Season-end personal summary ("Your Yala 2027: cost Rs X, income Rs Y, profit Rs Z").
- No cash incentives initially (they attract fake reports). Consider small airtime rewards only with strong verification, as a recorded decision.

## 8. How it flows into the system
```
app.farmer_reports (private) → nightly QA job → app.report_aggregates (k ≥ 5, anonymous)
   → API community prices / farm-gate factors (docs/05 L4)
   → seasonal retraining as extra labels after ≥ 2 seasons (docs/05 L5)
```
The ML pipeline reads **only** `app.report_aggregates` or a pseudonymised export (no contacts, coarse dates if needed) — never `app.user_contacts`.

## 9. Documents to draft (flag all for legal review)
- Privacy policy (si/ta/en).
- Consent screens (si/ta/en), versioned.
- DPIA.
- Data processing terms with vendors (hosting, SMS, push).
- Breach response procedure.
- Data sharing agreement template for research partners (aggregates only).
