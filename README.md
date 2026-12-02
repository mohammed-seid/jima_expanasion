# Jimma Expansion Tree Seedling Demand Study — Streamlit Dashboard

Interactive Streamlit analytics dashboard converted from [`analyze_and_upload_jimma_survey.qmd`](analyze_and_upload_jimma_survey.qmd) for the **One Acre Fund — Ethiopia Tree Seedling Demand Study (Jimma Expansion Survey)**.

## Key Features

- **Login Gate**: Supports app account login (`[auth.users]` in Streamlit secrets or `APP_USERNAME` / `APP_PASSWORD` environment variables) and direct KoboToolbox API Token verification.
- **Click-to-Fetch Live KoboToolbox Pipeline**: Fetches paginated submissions from KoboToolbox API v2 (`/api/v2/assets/{uid}/data/?format=json`) after sign-in, with an offline Excel/CSV upload fallback.
- **Mandatory Training Exclusion**: Automatically and unconditionally excludes all training/practice interviews (`is_training == 1`, `survey_mode == "training"`, or `enumerator == "test"`), filters pre-start dates (`2026-12-02` default, configurable), and deduplicates by respondent ID (`is_eligible -> has_consent -> latest end_dt`). Every KPI, table, chart, and export is computed strictly from the post-exclusion dataset.
- **9 Complete Section Tabs**:
  1. `Survey Progress` (Sections 1–2, funnel, Woreda/Kebele, Enumerator daily matrix)
  2. `Sec 3 Socioeconomic` (Demographics, age, education, marital status, Woreda breakdown)
  3. `Sec 4 Land & Livelihood` (Land units, farm tiers, income sources, major crops)
  4. `Sec 5 Current Trees` (16-species inventory, varieties, uses cross-tab, 3-year capacity)
  5. `Sec 6 Past Planting` (Volumes, paid share, prices ETB, sources, mortality, unmet demand, NGOs)
  6. `Sec 7 Constraints & Ext` (Constraints, support needs, DA cadence, nursery walk time)
  7. `Sec 8 Preference Ranking` (14+2 species leaderboard, Borda scores, rank tiers, uses, local nominations)
  8. `Sec 9 Future Demand & WTP` (WTP, base vs. +20% price elasticity, max WTP, additionality, 3-year demand)
  9. `Sec 10 Verification & Notes` (Duration audit, photo consent, GPS precision/drift map, submission roster)
- **One-Click OAF-Styled Excel Export**: Downloads a 9-tab formatted `.xlsx` workbook plus cleaned `.csv` datasets.

## Local Setup

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in your `[kobo]` token and `[auth.users]` credentials:

```bash
streamlit run app.py
```

## Deploying to Streamlit Community Cloud

1. Push this repository to GitHub (`.streamlit/secrets.toml` is gitignored so credentials are never committed).
2. In **Streamlit Community Cloud**, create a new app pointing to `app.py` on branch `main`.
3. Open **App Settings → Secrets** and paste the contents of `.streamlit/secrets.toml.example` with your real Kobo API token and user passwords.
