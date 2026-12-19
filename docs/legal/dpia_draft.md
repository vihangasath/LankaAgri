# DPIA: DRAFT v0 (needs legal / DPO review; see README)

| Item | Draft content |
|---|---|
| Processing | Farmers' planting, harvest, sales and price records linked to a pseudonymous ID and a DS division; phone number stored separately |
| Purpose | Personal farm record; anonymous district statistics (price/yield) to help farmers; model improvement using aggregates only |
| Data subjects | Smallholder and commercial farmers in Sri Lanka, including people with low digital literacy |
| Necessity & proportionality | Location kept at DS level; no name/NIC required; k >= 5 publication threshold; separate consents per purpose |
| Risks | (1) Re-identification of a farmer in a small DS division. (2) Income inference. (3) Phone number leak. (4) Misuse by buyers if price data reveals individuals. (5) Manipulation by fake reports. (6) Data subjects not understanding consent. (7) Vendor/cross-border exposure |
| Mitigations | (1) Publish at district level only, k >= 5, one vote per user. (2) No publication of individual values. (3) Phone in separate encrypted table and role. (4)/(5) medians, outlier flags, OTP, rate limits. (6) plain-language si/ta/en consent, officer-assisted mode. (7) Processor agreements; choose region deliberately |
| Residual risk | To be assessed by the reviewer after real hosting and SMS vendors are chosen |
| Sign-off | [Owner] [Legal] [Date]: NOT SIGNED |
