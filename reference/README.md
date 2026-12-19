# reference/

Small, version-controlled lookup tables. Rules:
- Rows empty/`false` mean "not yet verified" - never fill a value you cannot source.
- `fertilizer_recommendations.csv`, `crop_calendar.csv`, `crop_suitability.csv`, `crop_requirements.csv` are
  **header-only on purpose**: they must be digitised from DOA publications and verified by a second person
  (CLAUDE.md rule 5). Until then the API answers "Ask your Agriculture Instructor".
- `seasons.csv` is generated: `python -m agri_pipelines.seasons`.
