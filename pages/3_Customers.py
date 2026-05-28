import streamlit as st
import plotly.express as px
import pandas as pd
from utils.loader import load_data

st.set_page_config(page_title="Customer Analysis", page_icon="👥", layout="wide")

df = load_data()

# ISO-3 mapping for LATAM countries present in the dataset
COUNTRY_ISO = {
    "México": "MEX", "Brasil": "BRA", "República Dominicana": "DOM",
    "El Salvador": "SLV", "Cuba": "CUB", "Honduras": "HND",
    "Nicaragua": "NIC", "Guatemala": "GTM", "Argentina": "ARG",
    "Panamá": "PAN", "Colombia": "COL", "Venezuela": "VEN",
    "Perú": "PER", "Chile": "CHL", "Ecuador": "ECU",
    "Bolivia": "BOL", "Paraguay": "PRY", "Uruguay": "URY",
    "Costa Rica": "CRI", "Puerto Rico": "PRI", "Jamaica": "JAM",
    "Trinidad y Tobago": "TTO", "Haití": "HTI", "Belice": "BLZ",
    "Guyana": "GUY", "Surinam": "SUR", "Barbados": "BRB",
}

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

years = sorted(df["year"].unique())
selected_years = st.sidebar.multiselect("Year", years, default=years)

segments = sorted(df["segment"].unique())
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments)

regions = sorted(df["region"].unique())
selected_regions = st.sidebar.multiselect("Region", regions, default=regions)

mask = (
    df["year"].isin(selected_years)
    & df["segment"].isin(selected_segments)
    & df["region"].isin(selected_regions)
)
fdf = df[mask]

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Customer & Segment Analysis")
st.caption(f"{fdf['customer_id'].nunique():,} customers · {len(fdf):,} order lines")

st.divider()

# ── Customer-level aggregation ─────────────────────────────────────────────────
clv = (
    fdf.groupby(["customer_id", "customer_name", "segment"])
    .agg(
        total_sales=("sales", "sum"),
        total_profit=("profit", "sum"),
        orders=("order_id", "nunique"),
    )
    .reset_index()
)
clv["avg_order_value"] = clv["total_sales"] / clv["orders"]
orders_per_cust = clv["orders"]

# ── KPI cards ──────────────────────────────────────────────────────────────────
n_customers   = clv["customer_id"].nunique()
avg_orders    = orders_per_cust.mean()
avg_clv       = clv["total_sales"].mean()
pct_repeat    = (orders_per_cust >= 2).mean() * 100
avg_profit_c  = clv["total_profit"].mean()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Unique Customers",    f"{n_customers:,}")
k2.metric("Avg Orders / Customer", f"{avg_orders:.1f}")
k3.metric("Avg Customer Value",  f"${avg_clv:,.0f}")
k4.metric("Avg Profit / Customer", f"${avg_profit_c:,.0f}")
k5.metric("Repeat Customer Rate", f"{pct_repeat:.1f}%")

st.divider()

# ── Geographic sales map ───────────────────────────────────────────────────────
st.subheader("Sales by Country")

geo = fdf.groupby("country").agg(sales=("sales","sum"), customers=("customer_id","nunique")).reset_index()
geo["iso"] = geo["country"].map(COUNTRY_ISO)
geo_mapped = geo.dropna(subset=["iso"])

fig_map = px.choropleth(
    geo_mapped,
    locations="iso",
    color="sales",
    hover_name="country",
    hover_data={"sales": ":,.0f", "customers": True, "iso": False},
    color_continuous_scale="Blues",
    scope="south america",
    labels={"sales": "Sales (USD)"},
)
# extend scope to include Central America & Caribbean
fig_map.update_geos(
    scope="world",
    lataxis_range=[-60, 35],
    lonaxis_range=[-120, -30],
    showcoastlines=True,
    coastlinecolor="lightgray",
    showland=True,
    landcolor="whitesmoke",
    showocean=True,
    oceancolor="aliceblue",
)
fig_map.update_layout(margin=dict(t=0, l=0, r=0, b=0), coloraxis_colorbar_title="Sales (USD)")
st.plotly_chart(fig_map, width="stretch")

# ── Segment breakdown & order frequency ───────────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Sales & Profit by Segment")
    seg = (
        fdf.groupby("segment")
        .agg(sales=("sales","sum"), profit=("profit","sum"))
        .reset_index()
        .melt(id_vars="segment", var_name="metric", value_name="value")
    )
    fig_seg = px.bar(
        seg,
        x="segment",
        y="value",
        color="metric",
        barmode="group",
        labels={"segment": "", "value": "USD", "metric": ""},
        color_discrete_map={"sales": "#4C78A8", "profit": "#54A24B"},
    )
    fig_seg.update_layout(legend_title_text="")
    st.plotly_chart(fig_seg, width="stretch")

with col_right:
    st.subheader("Order Frequency Distribution")
    st.caption("How many orders has each customer placed?")
    freq = orders_per_cust.value_counts().sort_index().reset_index()
    freq.columns = ["orders", "customers"]
    fig_freq = px.bar(
        freq,
        x="orders",
        y="customers",
        labels={"orders": "Number of Orders", "customers": "Number of Customers"},
        color="customers",
        color_continuous_scale="Purples",
    )
    fig_freq.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_freq, width="stretch")

# ── Top 15 customers by revenue ────────────────────────────────────────────────
st.subheader("Top 15 Customers by Revenue")

top15 = clv.nlargest(15, "total_sales")
fig_top = px.bar(
    top15,
    x="total_sales",
    y="customer_name",
    orientation="h",
    color="segment",
    labels={"total_sales": "Total Sales (USD)", "customer_name": "", "segment": "Segment"},
    color_discrete_sequence=px.colors.qualitative.Set2,
    hover_data={"orders": True, "total_profit": ":,.0f", "avg_order_value": ":,.0f"},
)
fig_top.update_layout(
    yaxis=dict(categoryorder="total ascending"),
    legend_title_text="",
)
st.plotly_chart(fig_top, width="stretch")
