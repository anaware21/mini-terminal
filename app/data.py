import pandas as pd
import streamlit as st
from supabase import create_client

# Data lands once a day (see .github/workflows), so an hour-old cache is fine
# and keeps every widget click from re-querying Supabase.
CACHE_TTL = "1h"


@st.cache_resource
def _client():
    return create_client(st.secrets["SUPABASE_URL"], st.secrets["SUPABASE_ANON_KEY"])


def _daily_frame(rows, value_columns):
    df = pd.DataFrame(rows)
    if df.empty:
        return pd.DataFrame(columns=["date", *value_columns])
    df["date"] = pd.to_datetime(df["date"])
    df[value_columns] = df[value_columns].apply(pd.to_numeric)
    return df.sort_values("date").reset_index(drop=True)


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_gas():
    # One row per day, so PostgREST's default 1,000-row cap is years away.
    rows = (
        _client()
        .table("costco_daily_avg")
        .select("date, avg_reg_price, avg_prm_price, reg_station_count, prm_station_count")
        .order("date")
        .execute()
        .data
    )
    return _daily_frame(
        rows, ["avg_reg_price", "avg_prm_price", "reg_station_count", "prm_station_count"]
    )
