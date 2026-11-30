"""Reusable dashboard pieces: one Commodity spec -> one section.

Adding a commodity = define a Commodity in streamlit_app.py and append it to
SECTIONS. Every section gets the same stats table + chart layout.
"""
from dataclasses import dataclass
from html import escape
from typing import Callable, Optional

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# Surfaces and text match .streamlit/config.toml.
SURFACE = "#0A0A0A"
TEXT = "#B8B8AE"
TEXT_MUTED = "#7E7E76"
HAIRLINE = "#222220"
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

# Categorical series colors, assigned in this order and never cycled. Both
# validated against SURFACE (lightness band, CVD separation, 3:1 contrast).
# The brand amber #EF9F27 is too light for a data mark on this surface, so
# slot 1 is the darker amber step.
SERIES_COLORS = ("#C98500", "#3987E5")

RANGES = {
    "7D": pd.Timedelta(days=7),
    "1M": pd.DateOffset(months=1),
    "2M": pd.DateOffset(months=2),
    "6M": pd.DateOffset(months=6),
    "1Y": pd.DateOffset(years=1),
    "All": None,
}
DEFAULT_RANGE = "2M"


@dataclass(frozen=True)
class Series:
    column: str
    label: str
    color: str


@dataclass(frozen=True)
class Commodity:
    key: str
    title: str
    subtitle: str
    load: Callable[[], pd.DataFrame]  # must return a `date` column + series columns
    series: tuple[Series, ...]
    decimals: int = 2
    footnote: Optional[Callable[[pd.DataFrame], str]] = None


CSS = f"""
<style>
.mt-section-head {{
    display: flex; align-items: baseline; gap: 0.75rem;
    border-bottom: 1px solid {HAIRLINE}; padding-bottom: 0.4rem; margin: 1.25rem 0 0.75rem;
}}
.mt-section-head h2 {{
    font-size: 1rem; letter-spacing: 0.08em; margin: 0; padding: 0; color: {TEXT};
}}
.mt-section-head span {{ font-size: 0.8rem; color: {TEXT_MUTED}; }}
table.mt-stats {{
    width: 100%; border-collapse: collapse; font-family: {FONT};
    font-variant-numeric: tabular-nums; font-size: 0.9rem;
}}
table.mt-stats th, table.mt-stats td {{
    padding: 0.45rem 0.5rem; border: none; border-bottom: 1px solid {HAIRLINE};
    text-align: right; color: {TEXT}; background: transparent;
}}
table.mt-stats th {{ font-weight: 600; font-size: 0.75rem; letter-spacing: 0.06em; }}
table.mt-stats th:first-child, table.mt-stats td:first-child {{
    text-align: left; color: {TEXT_MUTED}; font-size: 0.75rem; letter-spacing: 0.06em;
}}
table.mt-stats tr.mt-current td:not(:first-child) {{ font-size: 1.15rem; font-weight: 600; }}
.block-container {{ padding-top: 2.5rem; }}
table.mt-stats .mt-swatch {{
    display: inline-block; width: 0.9rem; height: 2px; vertical-align: middle;
    margin-right: 0.4rem; border-radius: 1px;
}}
table.mt-stats .mt-sub {{
    display: block; font-size: 0.7rem; font-weight: 400; color: {TEXT_MUTED};
}}
.mt-foot {{ font-size: 0.72rem; color: {TEXT_MUTED}; margin-top: 0.5rem; }}
</style>
"""


def inject_css():
    st.markdown(CSS, unsafe_allow_html=True)


# --- stats -----------------------------------------------------------------

def _extreme(values, how):
    if values.empty:
        return None, None
    date = values.idxmax() if how == "max" else values.idxmin()
    return values[date], date


def summarize(df, column):
    """Current/yesterday/high/low for one series. `None` where there's no data."""
    values = df.set_index("date")[column].dropna()
    if values.empty:
        return None
    latest = values.index.max()
    week = values[values.index > latest - pd.Timedelta(days=7)]
    two_months = values[values.index > latest - pd.DateOffset(months=2)]
    return {
        "latest_date": latest,
        "current": values[latest],
        # Strictly the previous calendar day: a missed scrape shows as "—"
        # rather than silently comparing against an older day.
        "yesterday": values.get(latest - pd.Timedelta(days=1)),
        "7d_high": _extreme(week, "max"),
        "7d_low": _extreme(week, "min"),
        "2m_high": _extreme(two_months, "max"),
        "2m_low": _extreme(two_months, "min"),
    }


def _money(value, decimals):
    return "—" if value is None or pd.isna(value) else f"${value:,.{decimals}f}"


def _change(stats, decimals):
    if stats["yesterday"] is None or pd.isna(stats["yesterday"]):
        return "vs yday —"
    delta = stats["current"] - stats["yesterday"]
    arrow = "▲" if delta > 0 else "▼" if delta < 0 else "■"
    return f"{arrow} {delta:+.{decimals}f} vs yday"


def _extreme_cell(pair, decimals):
    value, date = pair
    if value is None:
        return "—"
    return f"{_money(value, decimals)}<span class='mt-sub'>{date:%b %d}</span>"


def stats_table(commodity, df):
    summaries = [summarize(df, s.column) for s in commodity.series]
    d = commodity.decimals

    def cells(fn):
        return "".join(f"<td>{fn(s) if s else '—'}</td>" for s in summaries)

    head = "".join(
        f"<th><span class='mt-swatch' style='background:{s.color}'></span>{escape(s.label.upper())}</th>"
        for s in commodity.series
    )
    rows = [
        ("mt-current", "CURRENT",
         cells(lambda s: f"{_money(s['current'], d)}<span class='mt-sub'>{_change(s, d)}</span>")),
        ("", "YESTERDAY", cells(lambda s: _money(s["yesterday"], d))),
        ("", "7D HIGH", cells(lambda s: _extreme_cell(s["7d_high"], d))),
        ("", "7D LOW", cells(lambda s: _extreme_cell(s["7d_low"], d))),
        ("", "2M HIGH", cells(lambda s: _extreme_cell(s["2m_high"], d))),
        ("", "2M LOW", cells(lambda s: _extreme_cell(s["2m_low"], d))),
    ]
    body = "".join(f"<tr class='{cls}'><td>{label}</td>{tds}</tr>" for cls, label, tds in rows)
    html = f"<table class='mt-stats'><thead><tr><th></th>{head}</tr></thead><tbody>{body}</tbody></table>"

    latest = max((s["latest_date"] for s in summaries if s), default=None)
    foot = [f"As of {latest:%b %d, %Y}"] if latest is not None else []
    if commodity.footnote:
        foot.append(commodity.footnote(df))
    st.markdown(html + f"<div class='mt-foot'>{' · '.join(foot)}</div>", unsafe_allow_html=True)


# --- chart -----------------------------------------------------------------

def _window(df, range_key):
    offset = RANGES[range_key]
    if offset is None or df.empty:
        return df
    return df[df["date"] > df["date"].max() - offset]


def _end_labels(fig, view, commodity):
    """Name each line at its right end, unless the ends are too close to read."""
    ends = []
    for s in commodity.series:
        values = view[["date", s.column]].dropna()
        if not values.empty:
            ends.append((s, values.iloc[-1]))
    if len(ends) < 2:
        return
    y_values = view[[s.column for s in commodity.series]].stack()
    span = (y_values.max() - y_values.min()) or 1
    gaps = sorted(row[s.column] for s, row in ends)
    if min(b - a for a, b in zip(gaps, gaps[1:])) / span < 0.08:
        return  # the legend + hover carry identity instead
    for s, row in ends:
        fig.add_annotation(
            x=row["date"], y=row[s.column], text=s.label, showarrow=False,
            xanchor="left", xshift=8, font=dict(color=TEXT, size=12),
        )


def price_chart(commodity, df, range_key):
    # Reindex to every calendar day so a missed scrape shows as a break in the
    # line instead of a straight segment bridging it.
    view = _window(df, range_key).set_index("date").asfreq("D").reset_index()
    fig = go.Figure()
    for s in commodity.series:
        fig.add_trace(go.Scatter(
            x=view["date"], y=view[s.column], name=s.label, mode="lines",
            line=dict(color=s.color, width=2, shape="linear"),
            connectgaps=False,
            hovertemplate=f"{s.label} %{{y:$,.{commodity.decimals}f}}<extra></extra>",
        ))
    _end_labels(fig, view, commodity)

    axis = dict(
        showgrid=True, gridcolor=HAIRLINE, gridwidth=1, zeroline=False, automargin=True,
        linecolor=HAIRLINE, tickfont=dict(color=TEXT_MUTED, size=11),
    )
    fig.update_layout(
        height=380,
        margin=dict(l=56, r=80, t=36, b=36),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        font=dict(family=FONT, color=TEXT),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#141414", bordercolor=HAIRLINE, font=dict(color=TEXT, family=FONT)),
        legend=dict(orientation="h", x=0, y=1.08, font=dict(color=TEXT, size=12), bgcolor="rgba(0,0,0,0)"),
        dragmode="zoom",
    )
    fig.update_xaxes(
        **{**axis, "showgrid": False}, hoverformat="%a %b %d, %Y",
        showspikes=True, spikemode="across", spikesnap="cursor",
        spikecolor=TEXT_MUTED, spikethickness=1, spikedash="solid",
    )
    fig.update_yaxes(**axis, tickprefix="$", tickformat=f",.{min(commodity.decimals, 2)}f", side="left")
    st.plotly_chart(
        fig, width="stretch", theme=None,
        config={"displayModeBar": False}, key=f"{commodity.key}_chart",
    )


# --- section ---------------------------------------------------------------

def render_section(commodity):
    st.markdown(
        f"<div class='mt-section-head'><h2>{escape(commodity.title.upper())}</h2>"
        f"<span>{escape(commodity.subtitle)}</span></div>",
        unsafe_allow_html=True,
    )
    try:
        df = commodity.load()
    except Exception as e:  # one broken source shouldn't take down the page
        st.error(f"Couldn't load {commodity.title}: {e}")
        return
    if df.empty:
        st.info(f"No {commodity.title} data yet.")
        return

    left, right = st.columns([1, 2], gap="large")
    with left:
        stats_table(commodity, df)
    with right:
        range_key = st.segmented_control(
            "Range", list(RANGES), default=DEFAULT_RANGE,
            key=f"{commodity.key}_range", label_visibility="collapsed",
        ) or DEFAULT_RANGE  # clicking the active option deselects it
        price_chart(commodity, df, range_key)
