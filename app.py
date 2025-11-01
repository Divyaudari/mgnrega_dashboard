"""
Our Voice — MGNREGA District Dashboard
Author: Assistant-Generated (Optimized for Rural India)
"""

import streamlit as st
import pandas as pd
import sqlite3
from datetime import datetime
import plotly.express as px
import json
import streamlit.components.v1 as components

DB_PATH = "mgnrega.db"

# -------------------------------------------------
# ✅ PAGE SETTINGS
# -------------------------------------------------
st.set_page_config(
    page_title="Our Voice — MGNREGA District Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------------------------------------
# ✅ DATABASE CONNECTION
# -------------------------------------------------
@st.cache_resource
def get_conn():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

conn = get_conn()

# -------------------------------------------------
# ✅ DATA LOADERS
# -------------------------------------------------
@st.cache_data(ttl=600)
def load_districts(_conn, state_name="UTTAR PRADESH"):
    q = """
    SELECT DISTINCT district_name 
    FROM monthly_performance 
    WHERE state_name = ? 
    ORDER BY district_name
    """
    df = pd.read_sql_query(q, _conn, params=(state_name,))
    return df['district_name'].tolist()

@st.cache_data(ttl=600)
def latest_month_data(_conn, district):
    q = """
    SELECT year_month, workers_engaged, person_days_generated, amount_spent, households_completed_jobs
    FROM monthly_performance
    WHERE district_name = ?
    ORDER BY year_month DESC
    LIMIT 1
    """
    df = pd.read_sql_query(q, _conn, params=(district,))
    if df.empty:
        return None
    return df.iloc[0].to_dict()

@st.cache_data(ttl=600)
def timeseries(_conn, district, rows=36):
    q = """
    SELECT year_month, workers_engaged, person_days_generated, amount_spent
    FROM monthly_performance
    WHERE district_name = ?
    ORDER BY year_month ASC
    LIMIT ?
    """
    df = pd.read_sql_query(q, _conn, params=(district, rows))
    if df.empty:
        return pd.DataFrame()

    def parse_date_safe(x):
        try:
            return pd.to_datetime(x, format="%Y-%m", errors="coerce")
        except:
            return pd.to_datetime(x, errors="coerce")
    df['year_month'] = df['year_month'].apply(parse_date_safe)
    df = df.dropna(subset=['year_month'])
    return df

@st.cache_data(ttl=600)
def latest_state_data(_conn, state_name="UTTAR PRADESH"):
    """Get latest available month data for all districts in a state."""
    q = """
    SELECT district_name, MAX(year_month) as latest_month
    FROM monthly_performance
    WHERE state_name = ?
    GROUP BY district_name
    """
    latest_months = pd.read_sql_query(q, _conn, params=(state_name,))
    if latest_months.empty:
        return pd.DataFrame()

    query = f"""
    SELECT mp.district_name, mp.workers_engaged, mp.person_days_generated, 
           mp.amount_spent, mp.households_completed_jobs, mp.year_month
    FROM monthly_performance mp
    JOIN ({q}) lm
    ON mp.district_name = lm.district_name AND mp.year_month = lm.latest_month
    WHERE mp.state_name = ?
    """
    df = pd.read_sql_query(query, _conn, params=(state_name, state_name))
    return df

# -------------------------------------------------
# ✅ HELPERS
# -------------------------------------------------
def format_number(n):
    if pd.isna(n):
        return "—"
    try:
        n = float(n)
    except:
        return str(n)
    if n >= 10**7:
        return f"{n/10**7:.2f} Cr"
    if n >= 10**5:
        return f"{n/10**5:.2f} L"
    return f"{int(n):,}"

# -------------------------------------------------
# ✅ HEADER
# -------------------------------------------------
st.markdown("""
# 👥 Our Voice — Our Rights  
### Making MGNREGA data simple for every citizen
""")

lang = st.sidebar.selectbox("Language / भाषा", ["English", "हिन्दी"])
enable_audio = st.sidebar.checkbox("🔊 Enable voice narration", value=False)
help_mode = st.sidebar.checkbox("💡 Show help tips", value=True)

districts = load_districts(conn, "UTTAR PRADESH")
if not districts:
    st.error("⚠️ Database is empty. Please run `etl_fetch.py` first.")
    st.stop()

st.sidebar.markdown("### Choose your District / अपने जिले का चयन करें")
district = st.sidebar.selectbox("District", districts, index=0)

latest = latest_month_data(conn, district)
if latest is None:
    st.warning("No data found for selected district.")
    st.stop()

lm = latest['year_month']
st.markdown("---")

# -------------------------------------------------
# ✅ METRICS
# -------------------------------------------------
col1, col2, col3, col4 = st.columns(4)
col1.metric("🧑‍🤝‍🧑 Workers", format_number(latest['workers_engaged']))
col2.metric("🛠️ Person Days", format_number(latest['person_days_generated']))
col3.metric("💰 Amount Spent", format_number(latest['amount_spent']))
col4.metric("🏠 Households", format_number(latest.get('households_completed_jobs', None)))

st.caption(f"📅 Latest data available for: {lm}")

# -------------------------------------------------
# ✅ AUDIO NARRATION
# -------------------------------------------------
# -------------------------------------------------
# ✅ AUDIO NARRATION (WORKING VERSION)
# -------------------------------------------------
if enable_audio:
    narration_text = {
        "English": f"District {district}. Latest month {lm}. "
                   f"Workers {format_number(latest['workers_engaged'])}. "
                   f"Person days {format_number(latest['person_days_generated'])}. "
                   f"Amount spent {format_number(latest['amount_spent'])}.",
        "हिन्दी": f"जिला {district}. नवीनतम महीना {lm}. "
                   f"कामगार {format_number(latest['workers_engaged'])}. "
                   f"व्यक्ति-दिन {format_number(latest['person_days_generated'])}. "
                   f"खर्च की राशि {format_number(latest['amount_spent'])} रुपये।"
    }[lang]

    # Working HTML-based speech synthesis
    components.html(f"""
        <div style="margin-top:10px;">
            <button id="speakButton" style="
                padding:10px 18px;
                border:none;
                border-radius:8px;
                background:#0078d4;
                color:white;
                font-weight:600;
                cursor:pointer;
            ">
                🔊 Play narration
            </button>
        </div>

        <script>
        const btn = document.getElementById("speakButton");
        if (btn) {{
            btn.addEventListener("click", () => {{
                const utterance = new SpeechSynthesisUtterance({json.dumps(narration_text)});
                utterance.lang = "{'hi-IN' if lang == 'हिन्दी' else 'en-US'}";
                speechSynthesis.cancel();  // stop previous speech if any
                speechSynthesis.speak(utterance);
            }});
        }}
        </script>
    """, height=80)

# -------------------------------------------------
# ✅ TRENDS (GRAPH SECTION)
# -------------------------------------------------

ts = timeseries(conn, district, rows=36)

if ts.empty:
    st.markdown("## 📈 Trends (Last 36 Months)")
    
else:
    ts = ts.sort_values("year_month")
    px.defaults.template = "plotly_white"
    px.defaults.color_continuous_scale = "Blues"

    st.markdown("### 🧑‍🤝‍🧑 Workers Engaged Over Time")
    fig1 = px.line(ts, x="year_month", y="workers_engaged",
                   title=f"Workers Engaged — {district}",
                   labels={"year_month": "Month", "workers_engaged": "Workers"})
    st.plotly_chart(fig1, use_container_width=True)

    st.markdown("### 💰 Amount Spent (₹) Over Time")
    fig2 = px.line(ts, x="year_month", y="amount_spent",
                   title=f"Total Expenditure — {district}",
                   labels={"year_month": "Month", "amount_spent": "Amount Spent (₹)"})
    st.plotly_chart(fig2, use_container_width=True)

    st.markdown("### 🛠️ Person Days Generated Over Time")
    fig3 = px.line(ts, x="year_month", y="person_days_generated",
                   title=f"Person Days Generated — {district}",
                   labels={"year_month": "Month", "person_days_generated": "Person Days"})
    st.plotly_chart(fig3, use_container_width=True)

# -------------------------------------------------
# ✅ STATE-WIDE COMPARISON CHARTS (NEW)
# -------------------------------------------------
st.markdown("## 🌾 Statewide Comparison (Latest Month)")

state_df = latest_state_data(conn, "UTTAR PRADESH")
if not state_df.empty:
    state_df["amount_per_household"] = state_df["amount_spent"] / state_df["households_completed_jobs"].replace(0, pd.NA)

    colA, colB = st.columns(2)

    with colA:
        st.markdown("### 🧑‍🤝‍🧑 Workers by District")
        figA = px.bar(state_df.sort_values("workers_engaged", ascending=False),
                      x="district_name", y="workers_engaged",
                      title="Workers Engaged (Latest Month)",
                      labels={"district_name": "District", "workers_engaged": "Workers"},
                      color="workers_engaged", color_continuous_scale="Blues")
        st.plotly_chart(figA, use_container_width=True)

    with colB:
        st.markdown("### 💰 Amount Spent per Household")
        figB = px.bar(state_df.sort_values("amount_per_household", ascending=False),
                      x="district_name", y="amount_per_household",
                      title="Amount Spent per Household (₹)",
                      labels={"district_name": "District", "amount_per_household": "₹ per Household"},
                      color="amount_per_household", color_continuous_scale="Greens")
        st.plotly_chart(figB, use_container_width=True)

    st.markdown("### 🛠️ Person Days Generated by District")
    figC = px.bar(state_df.sort_values("person_days_generated", ascending=False),
                  x="district_name", y="person_days_generated",
                  title="Person Days Generated by District",
                  labels={"district_name": "District", "person_days_generated": "Person Days"},
                  color="person_days_generated", color_continuous_scale="Oranges")
    st.plotly_chart(figC, use_container_width=True)
else:
    st.info("State-level comparison data unavailable.")

# -------------------------------------------------
# ✅ DOWNLOAD + FEEDBACK
# -------------------------------------------------
st.markdown("---")
st.markdown("### 📥 Download District Data")
df_download = pd.read_sql_query(
    "SELECT * FROM monthly_performance WHERE district_name = ? ORDER BY year_month DESC",
    conn, params=(district,)
)
st.download_button("Download CSV", df_download.to_csv(index=False).encode('utf-8'),
                   f"{district}_mgnrega.csv")

st.markdown("---")
st.markdown("### 💬 Feedback / सुझाव")
fb = st.text_area("Tell us what could be improved:")
if st.button("Submit Feedback"):
    st.success("✅ Thank you! Your feedback has been recorded locally (demo).")

st.caption("Designed for rural accessibility: Hindi support, narration, and simple visuals.")
