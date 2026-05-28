import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
from utils.loader import load_data

st.set_page_config(page_title="Sales KPIs", page_icon="📈", layout="wide")

df = load_data()

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

min_date = df["order_date"].min().date()
max_date = df["order_date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)

segments = sorted(df["segment"].unique())
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments)

ship_modes = sorted(df["ship_mode"].unique())
selected_ship_modes = st.sidebar.multiselect("Ship Mode", ship_modes, default=ship_modes)

# guard: date_input returns a tuple only once both dates are picked
if len(date_range) != 2:
    st.info("Select a complete date range to continue.")
    st.stop()

start, end = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])

mask = (
    df["order_date"].between(start, end)
    & df["segment"].isin(selected_segments)
    & df["ship_mode"].isin(selected_ship_modes)
)
fdf = df[mask]

# previous-period window for YoY deltas (same duration, one year back)
delta = end - start
prev_start = start - pd.DateOffset(years=1)
prev_end = end - pd.DateOffset(years=1)
prev_mask = (
    df["order_date"].between(prev_start, prev_end)
    & df["segment"].isin(selected_segments)
    & df["ship_mode"].isin(selected_ship_modes)
)
pdf = df[prev_mask]

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Sales KPIs & Trends")
st.caption(f"{start.date()} → {end.date()}  ·  {len(fdf):,} order lines")

st.divider()

# ── KPI helpers ────────────────────────────────────────────────────────────────
def safe_delta(current, previous):
    if previous == 0:
        return None
    return f"{(current - previous) / previous * 100:+.1f}%"

cur_sales   = fdf["sales"].sum()
cur_profit  = fdf["profit"].sum()
cur_orders  = fdf["order_id"].nunique()
cur_aov     = cur_sales / cur_orders if cur_orders else 0
cur_margin  = cur_profit / cur_sales * 100 if cur_sales else 0

prev_sales  = pdf["sales"].sum()
prev_profit = pdf["profit"].sum()
prev_orders = pdf["order_id"].nunique()
prev_aov    = prev_sales / prev_orders if prev_orders else 0
prev_margin = pdf["profit"].sum() / pdf["sales"].sum() * 100 if pdf["sales"].sum() else 0

# ── KPI cards ──────────────────────────────────────────────────────────────────
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Sales",      f"${cur_sales:,.0f}",   delta=safe_delta(cur_sales,  prev_sales))
k2.metric("Total Profit",     f"${cur_profit:,.0f}",  delta=safe_delta(cur_profit, prev_profit))
k3.metric("Orders",           f"{cur_orders:,}",      delta=safe_delta(cur_orders, prev_orders))
k4.metric("Avg Order Value",  f"${cur_aov:,.0f}",     delta=safe_delta(cur_aov,    prev_aov))
k5.metric("Profit Margin",    f"{cur_margin:.1f}%",   delta=safe_delta(cur_margin, prev_margin))

st.divider()

# ── Year-over-year monthly overlay ────────────────────────────────────────────
st.subheader("Monthly Sales — Year-over-Year")

yoy = (
    df[df["segment"].isin(selected_segments) & df["ship_mode"].isin(selected_ship_modes)]
    .assign(month_num=df["order_date"].dt.month, year=df["year"].astype(str))
    .groupby(["year", "month_num"])["sales"]
    .sum()
    .reset_index()
)
yoy["month_label"] = pd.to_datetime(yoy["month_num"], format="%m").dt.strftime("%b")

fig_yoy = px.line(
    yoy,
    x="month_num",
    y="sales",
    color="year",
    markers=True,
    labels={"month_num": "Month", "sales": "Sales (USD)", "year": "Year"},
    color_discrete_sequence=px.colors.qualitative.Set2,
)
fig_yoy.update_layout(
    xaxis=dict(tickmode="array", tickvals=list(range(1, 13)),
               ticktext=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]),
    legend_title_text="",
)
st.plotly_chart(fig_yoy, width="stretch")

# ── Quarterly sales & ship mode ────────────────────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Quarterly Sales by Year")
    quarterly = (
        fdf.assign(quarter=fdf["order_date"].dt.to_period("Q").astype(str))
        .groupby("quarter")["sales"]
        .sum()
        .reset_index()
        .sort_values("quarter")
    )
    quarterly["year"]  = quarterly["quarter"].str[:4]
    quarterly["label"] = quarterly["quarter"].str[-2:]   # Q1, Q2 …

    fig_q = px.bar(
        quarterly,
        x="label",
        y="sales",
        color="year",
        barmode="group",
        labels={"label": "Quarter", "sales": "Sales (USD)", "year": "Year"},
        color_discrete_sequence=px.colors.qualitative.Set2,
    )
    fig_q.update_layout(legend_title_text="")
    st.plotly_chart(fig_q, width="stretch")

with col_right:
    st.subheader("Sales by Ship Mode")
    ship = fdf.groupby("ship_mode")["sales"].sum().reset_index().sort_values("sales")
    fig_ship = px.bar(
        ship,
        x="sales",
        y="ship_mode",
        orientation="h",
        labels={"sales": "Sales (USD)", "ship_mode": ""},
        color="sales",
        color_continuous_scale="Blues",
    )
    fig_ship.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_ship, width="stretch")

# ── Discount impact ────────────────────────────────────────────────────────────
st.subheader("Discount Impact on Profit Margin")

disc = fdf.copy()
disc["discount_bucket"] = pd.cut(
    disc["discount"],
    bins=[-0.001, 0.0, 0.1, 0.2, 0.3, 1.0],
    labels=["0%", "1–10%", "11–20%", "21–30%", ">30%"],
)
disc_agg = (
    disc.groupby("discount_bucket", observed=True)
    .agg(avg_margin=("profit_margin", "mean"), order_count=("order_id", "count"))
    .reset_index()
)
disc_agg["avg_margin_pct"] = disc_agg["avg_margin"] * 100

fig_disc = px.bar(
    disc_agg,
    x="discount_bucket",
    y="avg_margin_pct",
    text=disc_agg["avg_margin_pct"].map(lambda v: f"{v:.1f}%"),
    labels={"discount_bucket": "Discount Range", "avg_margin_pct": "Avg Profit Margin (%)"},
    color="avg_margin_pct",
    color_continuous_scale="RdYlGn",
)
fig_disc.update_traces(textposition="outside")
fig_disc.update_layout(coloraxis_showscale=False, yaxis_ticksuffix="%")
st.plotly_chart(fig_disc, width="stretch")
