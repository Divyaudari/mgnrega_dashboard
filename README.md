# Our Voice — Our Rights (MGNREGA Dashboard) - Real ETL

This repository contains a Streamlit app and an ETL that fetches the **District-wise MGNREGA Data at a Glance** dataset
from data.gov.in using resource id `ee03643a-ee4c-48c2-ac30-9f2ff26ab722` and the provided API key.

Files:
- app.py — Streamlit app
- etl_fetch.py — ETL script that pulls from data.gov.in and upserts into `mgnrega.db`
- mgnrega.db — SQLite DB (seeded demo if live fetch fails)
- requirements.txt, Dockerfile, docker-compose.yml
- nginx.conf and mgnrega.service (systemd) sample configs
- .env.example and README with instructions

## How ETL works
- Pages through data.gov.in using `offset` and `limit` parameters.
- Attempts to parse common field names for district, state, year/month, workers, person-days, amount, households.
- Upserts records into `monthly_performance` table (unique on district+year_month).
- If fetching fails for any reason (e.g., network, rate-limits), ETL falls back to seeding a demo dataset so the app remains usable.

## Quick start (local)
1. unzip or clone the project into a folder.
2. (Recommended) create a Python virtual environment:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Run the ETL to fetch data and populate local DB:
   ```bash
   python etl_fetch.py
   ```
   - If the ETL can reach data.gov.in, it will pull real records for the supplied state (UTTAR PRADESH filter is applied).
   - If the network call fails, it will seed demo data (50 districts, 36 months) so you can run the UI.
4. Run Streamlit:
   ```bash
   streamlit run app.py
   ```
5. Open http://localhost:8501 in your browser.

## Notes on credentials
- The provided API key is embedded in `etl_fetch.py` for convenience in this demo. For production, move keys to environment variables or a secrets manager and don't commit them to repos.
- Adjust `PAGE_LIMIT` and `SLEEP_BETWEEN` in `etl_fetch.py` if you hit rate limits or want slower pacing.

---
Generated on 2025-11-01T06:47:44.500327
