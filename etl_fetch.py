# etl_fetch.py — Fetch and store MGNREGA data from data.gov.in
import requests, sqlite3, json, time, traceback
from datetime import datetime
import pandas as pd
import random

# -------------------------------
# CONFIGURATION
# -------------------------------
API_KEY = "579b464db66ec23bdd0000014c7b9e9c908a467f6229ba32bf92a994"
RESOURCE_ID = "ee03643a-ee4c-48c2-ac30-9f2ff26ab722"
STATE_NAME = "UTTAR PRADESH"
DB_PATH = "mgnrega.db"

PAGE_LIMIT = 5000
SLEEP_BETWEEN = 0.5  # polite delay between requests

# -------------------------------
# DATABASE SCHEMA
# -------------------------------
def create_schema(conn):
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS monthly_performance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        state_name TEXT,
        district_name TEXT,
        year_month TEXT,
        workers_engaged REAL,
        person_days_generated REAL,
        amount_spent REAL,
        households_completed_jobs REAL,
        raw_json TEXT,
        updated_at TEXT,
        UNIQUE(district_name, year_month)
    );
    """)
    conn.commit()

# -------------------------------
# RECORD NORMALIZATION
# -------------------------------
def normalize_key(k):
    return ''.join(ch.lower() for ch in k if ch.isalnum())

def extract_fields(record):
    """Extracts district/state/year_month and numeric indicators flexibly."""
    r = {'raw': record}

    # State / District
    for key in record.keys():
        nk = normalize_key(key)
        val = str(record[key]).strip()
        if 'district' in nk and 'district_name' not in r:
            r['district_name'] = val
        if 'state' in nk and 'state_name' not in r:
            r['state_name'] = val

    # Month / Year
    if 'year_month' in record:
        r['year_month'] = str(record.get('year_month'))
    else:
        month = None; year = None
        for key in record:
            nk = normalize_key(key)
            if nk in ['month', 'monthname', 'monthyear']:
                month = str(record[key])
            elif nk in ['year', 'fiscalyear', 'finyear']:
                year = str(record[key])
        if year and month:
            r['year_month'] = f"{year}-{month}"
        else:
            r['year_month'] = None

    # Numeric fields
    num_map = {
        'workers_engaged': ['workers', 'personsworked', 'totalworkers'],
        'person_days_generated': ['persondays', 'mandays', 'persondaysgenerated'],
        'amount_spent': ['amount', 'expenditure', 'wagespaid', 'totalexp'],
        'households_completed_jobs': ['households', 'hhcompleted', 'familiesworked']
    }

    for out_field, patterns in num_map.items():
        val = None
        for k in record:
            nk = normalize_key(k)
            if any(p in nk for p in patterns):
                val = record[k]
                break
        try:
            if val is not None:
                r[out_field] = float(str(val).replace(',', '').strip())
            else:
                r[out_field] = None
        except:
            r[out_field] = None

    return r

# -------------------------------
# FETCH LOOP
# -------------------------------
def upsert_row(conn, row):
    cur = conn.cursor()
    cur.execute("""
    INSERT INTO monthly_performance (state_name, district_name, year_month,
        workers_engaged, person_days_generated, amount_spent, households_completed_jobs,
        raw_json, updated_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(district_name, year_month) DO UPDATE SET
        workers_engaged=excluded.workers_engaged,
        person_days_generated=excluded.person_days_generated,
        amount_spent=excluded.amount_spent,
        households_completed_jobs=excluded.households_completed_jobs,
        raw_json=excluded.raw_json,
        updated_at=excluded.updated_at
    """, (
        row.get('state_name'),
        row.get('district_name'),
        row.get('year_month'),
        row.get('workers_engaged'),
        row.get('person_days_generated'),
        row.get('amount_spent'),
        row.get('households_completed_jobs'),
        json.dumps(row.get('raw')),
        datetime.utcnow().isoformat()
    ))
    conn.commit()

def fetch_and_store():
    base_url = f"https://api.data.gov.in/resource/{RESOURCE_ID}"
    conn = sqlite3.connect(DB_PATH)
    create_schema(conn)
    offset = 0
    total_stored = 0

    try:
        while True:
            params = {
                "api-key": API_KEY,
                "format": "json",
                "limit": PAGE_LIMIT,
                "offset": offset
            }
            print("Fetching batch offset:", offset)
            res = requests.get(base_url, params=params, timeout=60)
            if res.status_code != 200:
                raise Exception(f"API error: {res.status_code}")
            data = res.json()
            records = data.get("records") or data.get("data") or []
            if not records:
                print("No more records found.")
                break

            for rec in records:
                parsed = extract_fields(rec)
                if parsed.get('state_name') and STATE_NAME.lower() not in parsed['state_name'].lower():
                    continue
                if parsed.get('district_name') and parsed.get('year_month'):
                    upsert_row(conn, parsed)
                    total_stored += 1

            offset += PAGE_LIMIT
            if len(records) < PAGE_LIMIT:
                break
            time.sleep(SLEEP_BETWEEN)

        print(f"✅ Done. Total {total_stored} rows stored in {DB_PATH}.")

    except Exception as e:
        print("⚠️ Error fetching API:", e)
        traceback.print_exc()
        print("Seeding demo data instead...")
        seed_demo_data(conn)

    finally:
        conn.close()

# -------------------------------
# DEMO SEEDING (fallback)
# -------------------------------
def seed_demo_data(conn):
    cur = conn.cursor()
    print("Seeding 36 months demo data for 10 districts...")
    months = pd.date_range(end=pd.Timestamp.today(), periods=36, freq='M').to_period('M')
    for d in range(10):
        district = f"District {d+1}"
        for m in months:
            ym = m.strftime("%Y-%m")
            cur.execute("""
            INSERT OR REPLACE INTO monthly_performance (
                state_name, district_name, year_month, workers_engaged,
                person_days_generated, amount_spent, households_completed_jobs,
                raw_json, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                STATE_NAME, district, ym,
                random.randint(500, 50000),
                random.randint(1000, 200000),
                random.randint(1_00_000, 50_00_000),
                random.randint(10, 5000),
                json.dumps({}),
                datetime.utcnow().isoformat()
            ))
    conn.commit()
    print("✅ Demo data inserted.")

# -------------------------------
# MAIN ENTRY
# -------------------------------
if __name__ == "__main__":
    fetch_and_store()
