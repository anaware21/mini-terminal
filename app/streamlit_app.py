import streamlit as st

from components import SERIES_COLORS, Commodity, Series, inject_css, render_section
from data import load_gas

st.set_page_config(page_title="Mini Terminal", layout="wide")
inject_css()


def _gas_coverage(df):
    latest = df.iloc[-1]
    return f"{int(latest['reg_station_count'])} stations reporting"


GAS = Commodity(
    key="gas",
    title="Gas",
    subtitle="Costco network average · $/gal",
    load=load_gas,
    series=(
        Series("avg_reg_price", "Regular", SERIES_COLORS[0]),
        Series("avg_prm_price", "Premium", SERIES_COLORS[1]),
    ),
    decimals=3,  # pump prices are quoted to the tenth of a cent
    footnote=_gas_coverage,
)

# New commodities go here, in display order (top to bottom).
SECTIONS = [GAS]

if "SUPABASE_URL" not in st.secrets or "SUPABASE_ANON_KEY" not in st.secrets:
    st.error(
        "Missing Supabase credentials. Copy `.streamlit/secrets.toml.example` to "
        "`.streamlit/secrets.toml` and fill in the URL and **anon** key."
    )
    st.stop()

st.markdown("## MINI TERMINAL")
for commodity in SECTIONS:
    render_section(commodity)
