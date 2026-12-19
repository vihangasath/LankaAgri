# Legal drafts: NOT LEGAL ADVICE, NOT FOR USE UNTIL REVIEWED

Everything in this folder is a **working draft written by an AI assistant** to save a lawyer's time.
None of it has been reviewed by a lawyer or a native Sinhala/Tamil speaker. Per `docs/09` section 1, **do not collect
real farmer data until**:

1. A Sri Lankan lawyer has reviewed `privacy_policy_draft.md`, `dpia_draft.md` and `reference/consent_texts.json`
   and vendor terms (hosting, SMS, push), including cross-border transfer rules if any host is outside Sri Lanka.
2. Native speakers have reviewed the si/ta consent text (plain language, farmers reading on a phone).
3. The Act's in-force dates and the DPA's guidance have been re-checked (core obligations: 1 January 2027).

The app refuses to store reports without a granted, un-withdrawn `farm_record` consent (`api/services/reports.py`),
and aggregates are published only with k >= 5 distinct reporters (enforced in code AND by a database CHECK).
