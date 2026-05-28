import streamlit as st
import plotly.express as px
import pandas as pd
from utils.loader import load_data

st.set_page_config(page_title="Product Analysis", page_icon="📦", layout="wide")

df = load_data()

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

years = sorted(df["year"].unique())
selected_years = st.sidebar.multiselect("Year", years, default=years)

categories = sorted(df["category"].unique())
selected_categories = st.sidebar.multiselect("Category", categories, default=categories)

# subcategory list narrows when category selection changes
available_subs = sorted(df[df["category"].isin(selected_categories)]["subcategory"].unique())
selected_subs = st.sidebar.multiselect("Subcategory", available_subs, default=available_subs)

mask = (
    df["year"].isin(selected_years)
    & df["category"].isin(selected_categories)
    & df["subcategory"].isin(selected_subs)
)
fdf = df[mask]

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Product & Category Analysis")
st.caption(f"{len(fdf):,} order lines · {fdf['product_name'].nunique():,} distinct products")

st.divider()

# ── KPI cards ──────────────────────────────────────────────────────────────────
total_sales  = fdf["sales"].sum()
total_profit = fdf["profit"].sum()
avg_margin   = fdf["profit_margin"].mean() * 100
n_products   = fdf["product_name"].nunique()
n_losers     = (fdf.groupby("product_name")["profit"].sum() < 0).sum()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Total Sales",       f"${total_sales:,.0f}")
k2.metric("Total Profit",      f"${total_profit:,.0f}")
k3.metric("Avg Profit Margin", f"{avg_margin:.1f}%")
k4.metric("Distinct Products", f"{n_products:,}")
k5.metric("Loss-making SKUs",  f"{n_losers:,}", delta=f"{n_losers/n_products*100:.0f}% of portfolio", delta_color="inverse")

st.divider()

# ── Treemap: category → subcategory ───────────────────────────────────────────
st.subheader("Sales Breakdown — Category → Subcategory")

tree = (
    fdf.groupby(["category", "subcategory"])
    .agg(sales=("sales", "sum"), profit=("profit", "sum"))
    .reset_index()
)
tree["margin_pct"] = tree["profit"] / tree["sales"] * 100

fig_tree = px.treemap(
    tree,
    path=["category", "subcategory"],
    values="sales",
    color="margin_pct",
    color_continuous_scale="RdYlGn",
    color_continuous_midpoint=0,
    custom_data=["margin_pct"],
    labels={"sales": "Sales (USD)", "margin_pct": "Margin %"},
)
fig_tree.update_traces(
    hovertemplate="<b>%{label}</b><br>Sales: $%{value:,.0f}<br>Margin: %{customdata[0]:.1f}%<extra></extra>"
)
fig_tree.update_layout(margin=dict(t=30, l=0, r=0, b=0))
st.plotly_chart(fig_tree, width="stretch")

# ── Top vs bottom products ─────────────────────────────────────────────────────
col_left, col_right = st.columns(2)

prod_agg = (
    fdf.groupby("product_name")
    .agg(sales=("sales", "sum"), profit=("profit", "sum"), qty=("quantity", "sum"))
    .reset_index()
)

with col_left:
    st.subheader("Top 15 Products by Revenue")
    top15 = prod_agg.nlargest(15, "sales")
    fig_top = px.bar(
        top15,
        x="sales",
        y="product_name",
        orientation="h",
        labels={"sales": "Sales (USD)", "product_name": ""},
        color="sales",
        color_continuous_scale="Blues",
    )
    fig_top.update_layout(
        yaxis=dict(categoryorder="total ascending"),
        coloraxis_showscale=False,
    )
    st.plotly_chart(fig_top, width="stretch")

with col_right:
    st.subheader("Bottom 15 Products by Profit")
    bot15 = prod_agg.nsmallest(15, "profit")
    fig_bot = px.bar(
        bot15,
        x="profit",
        y="product_name",
        orientation="h",
        labels={"profit": "Profit (USD)", "product_name": ""},
        color="profit",
        color_continuous_scale="Reds_r",
    )
    fig_bot.update_layout(
        yaxis=dict(categoryorder="total descending"),
        coloraxis_showscale=False,
    )
    st.plotly_chart(fig_bot, width="stretch")

# ── Subcategory bubble: sales vs margin ───────────────────────────────────────
st.subheader("Subcategory Performance — Sales vs Profit Margin")
st.caption("Bubble size = total quantity sold")

sub_agg = (
    fdf.groupby(["subcategory", "category"])
    .agg(sales=("sales", "sum"), profit=("profit", "sum"), qty=("quantity", "sum"))
    .reset_index()
)
sub_agg["margin_pct"] = sub_agg["profit"] / sub_agg["sales"] * 100

fig_bub = px.scatter(
    sub_agg,
    x="sales",
    y="margin_pct",
    size="qty",
    color="category",
    text="subcategory",
    labels={"sales": "Total Sales (USD)", "margin_pct": "Profit Margin (%)", "category": "Category"},
    color_discrete_sequence=px.colors.qualitative.Set2,
    size_max=60,
)
fig_bub.update_traces(textposition="top center")
fig_bub.add_hline(y=0, line_dash="dash", line_color="red", opacity=0.4)
fig_bub.update_layout(legend_title_text="")
st.plotly_chart(fig_bub, width="stretch")
