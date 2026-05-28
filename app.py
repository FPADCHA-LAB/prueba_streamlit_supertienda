import streamlit as st
import plotly.express as px
from utils.loader import load_data

st.set_page_config(
    page_title="Supertienda Dashboard",
    page_icon="🏪",
    layout="wide",
)

df = load_data()

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

years = sorted(df["year"].unique())
selected_years = st.sidebar.multiselect("Year", years, default=years)

segments = sorted(df["segment"].unique())
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments)

categories = sorted(df["category"].unique())
selected_categories = st.sidebar.multiselect("Category", categories, default=categories)

mask = (
    df["year"].isin(selected_years)
    & df["segment"].isin(selected_segments)
    & df["category"].isin(selected_categories)
)
fdf = df[mask]

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Supertienda — Sales Overview")
st.caption(f"{len(fdf):,} orders matching current filters")

# ── KPI cards ──────────────────────────────────────────────────────────────────
total_sales = fdf["sales"].sum()
total_profit = fdf["profit"].sum()
total_orders = fdf["order_id"].nunique()
avg_margin = (total_profit / total_sales * 100) if total_sales else 0
returned_pct = fdf["returned"].mean() * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Sales", f"${total_sales:,.0f}")
k2.metric("Total Profit", f"${total_profit:,.0f}")
k3.metric("Orders", f"{total_orders:,}")
k4.metric("Profit Margin", f"{avg_margin:.1f}%")
k5.metric("Return Rate", f"{returned_pct:.1f}%")

st.divider()

# ── Monthly revenue trend ──────────────────────────────────────────────────────
monthly = (
    fdf.groupby("month")[["sales", "profit"]]
    .sum()
    .reset_index()
    .sort_values("month")
)

fig = px.line(
    monthly,
    x="month",
    y=["sales", "profit"],
    labels={"month": "Month", "value": "USD", "variable": "Metric"},
    title="Monthly Sales & Profit",
    color_discrete_map={"sales": "#4C78A8", "profit": "#54A24B"},
)
fig.update_layout(xaxis_tickangle=-45, legend_title_text="")
st.plotly_chart(fig, width="stretch")

# ── Sales by category & region ─────────────────────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    cat_sales = fdf.groupby("category")["sales"].sum().reset_index().sort_values("sales")
    fig_cat = px.bar(
        cat_sales,
        x="sales",
        y="category",
        orientation="h",
        title="Sales by Category",
        labels={"sales": "USD", "category": ""},
        color="sales",
        color_continuous_scale="Blues",
    )
    fig_cat.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_cat, width="stretch")

with col_right:
    reg_sales = fdf.groupby("region")["sales"].sum().reset_index().sort_values("sales")
    fig_reg = px.bar(
        reg_sales,
        x="sales",
        y="region",
        orientation="h",
        title="Sales by Region",
        labels={"sales": "USD", "region": ""},
        color="sales",
        color_continuous_scale="Greens",
    )
    fig_reg.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_reg, width="stretch")
