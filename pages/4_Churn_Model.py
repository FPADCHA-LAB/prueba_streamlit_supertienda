import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import numpy as np
import pickle
from utils.loader import load_data

st.set_page_config(page_title="Churn Prediction", page_icon="🔮", layout="wide")

df = load_data()

@st.cache_data
def load_model():
    with open("models/churn_model.pkl", "rb") as f:
        return pickle.load(f)

model = load_model()

# ── Reconstruct RFM features per customer ─────────────────────────────────────
@st.cache_data
def build_rfm(data: pd.DataFrame) -> pd.DataFrame:
    max_date = data["order_date"].max()

    rfm = (
        data.groupby(["customer_id", "customer_name", "segment"])
        .agg(
            last_order=("order_date", "max"),
            frequency=("order_id", "nunique"),
            total_sales=("sales", "sum"),
            total_profit=("profit", "sum"),
            return_rate=("returned", "mean"),
        )
        .reset_index()
    )
    rfm["recency_days"] = (max_date - rfm["last_order"]).dt.days

    # categorise matching original training label scheme
    rfm["Recencia_Cat"] = pd.qcut(
        rfm["recency_days"], q=4, labels=["Muy_Bajo", "Bajo", "Medio", "Alto"]
    )
    rfm["Frecuencia_Cat"] = pd.qcut(
        rfm["frequency"].rank(method="first"), q=3, labels=["Bajo", "Medio", "Alto"]
    )
    rfm["DevolucionTasa_Cat"] = pd.qcut(
        rfm["return_rate"].rank(method="first"), q=3, labels=["Bajo", "Medio", "Alto"]
    )

    # one-hot encode to match model feature names exactly
    rfm = pd.get_dummies(rfm, columns=["Recencia_Cat", "Frecuencia_Cat", "DevolucionTasa_Cat"])

    # ensure all expected columns exist (fill missing with 0)
    for col in model.feature_names_in_:
        if col not in rfm.columns:
            rfm[col] = 0

    return rfm

rfm = build_rfm(df)

X = rfm[model.feature_names_in_]
rfm["churn_prob"]     = model.predict_proba(X)[:, 1]
rfm["churn_pred"]     = model.predict(X)
rfm["risk_label"]     = pd.cut(
    rfm["churn_prob"],
    bins=[-0.001, 0.33, 0.66, 1.0],
    labels=["Low", "Medium", "High"],
)

# ── Sidebar filters ────────────────────────────────────────────────────────────
st.sidebar.title("Filters")

segments = sorted(df["segment"].unique())
selected_segments = st.sidebar.multiselect("Segment", segments, default=segments)

risk_levels = ["Low", "Medium", "High"]
selected_risks = st.sidebar.multiselect("Risk Level", risk_levels, default=risk_levels)

frf = rfm[
    rfm["segment"].isin(selected_segments)
    & rfm["risk_label"].isin(selected_risks)
]

# ── Header ─────────────────────────────────────────────────────────────────────
st.title("Customer Churn Prediction")
st.caption("Random Forest · RFM features (Recency, Frequency, Return Rate, Sales, Profit)")

st.divider()

# ── KPI cards ──────────────────────────────────────────────────────────────────
n_total  = len(frf)
n_high   = (frf["risk_label"] == "High").sum()
n_medium = (frf["risk_label"] == "Medium").sum()
n_low    = (frf["risk_label"] == "Low").sum()
avg_prob = frf["churn_prob"].mean() * 100

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Customers Scored",  f"{n_total:,}")
k2.metric("High Risk",         f"{n_high:,}",   delta=f"{n_high/n_total*100:.0f}%", delta_color="inverse")
k3.metric("Medium Risk",       f"{n_medium:,}", delta=f"{n_medium/n_total*100:.0f}%", delta_color="off")
k4.metric("Low Risk",          f"{n_low:,}",    delta=f"{n_low/n_total*100:.0f}%", delta_color="normal")
k5.metric("Avg Churn Prob.",   f"{avg_prob:.1f}%")

st.divider()

# ── Risk distribution & feature importances ───────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Churn Risk Distribution by Segment")
    risk_seg = (
        frf.groupby(["segment", "risk_label"])
        .size()
        .reset_index(name="count")
    )
    fig_risk = px.bar(
        risk_seg,
        x="segment",
        y="count",
        color="risk_label",
        barmode="stack",
        labels={"segment": "", "count": "Customers", "risk_label": "Risk"},
        color_discrete_map={"Low": "#54A24B", "Medium": "#F58518", "High": "#E45756"},
        category_orders={"risk_label": ["Low", "Medium", "High"]},
    )
    fig_risk.update_layout(legend_title_text="")
    st.plotly_chart(fig_risk, width="stretch")

with col_right:
    st.subheader("Feature Importances")
    importances = pd.DataFrame({
        "feature": model.feature_names_in_,
        "importance": model.feature_importances_,
    }).sort_values("importance")
    fig_imp = px.bar(
        importances,
        x="importance",
        y="feature",
        orientation="h",
        labels={"importance": "Importance", "feature": ""},
        color="importance",
        color_continuous_scale="Blues",
    )
    fig_imp.update_layout(coloraxis_showscale=False)
    st.plotly_chart(fig_imp, width="stretch")

# ── Churn probability histogram ────────────────────────────────────────────────
st.subheader("Churn Probability Distribution")
fig_hist = px.histogram(
    frf,
    x="churn_prob",
    color="risk_label",
    nbins=30,
    labels={"churn_prob": "Churn Probability", "risk_label": "Risk"},
    color_discrete_map={"Low": "#54A24B", "Medium": "#F58518", "High": "#E45756"},
    category_orders={"risk_label": ["Low", "Medium", "High"]},
    opacity=0.85,
)
fig_hist.update_layout(barmode="overlay", legend_title_text="")
st.plotly_chart(fig_hist, width="stretch")

# ── High-risk customer table ───────────────────────────────────────────────────
st.subheader("High-Risk Customers")

high_risk = (
    frf[frf["risk_label"] == "High"]
    [[
        "customer_name", "segment", "recency_days", "frequency",
        "total_sales", "total_profit", "return_rate", "churn_prob",
    ]]
    .sort_values("churn_prob", ascending=False)
    .rename(columns={
        "customer_name": "Customer",
        "segment": "Segment",
        "recency_days": "Days Since Last Order",
        "frequency": "Orders",
        "total_sales": "Total Sales",
        "total_profit": "Total Profit",
        "return_rate": "Return Rate",
        "churn_prob": "Churn Probability",
    })
)
high_risk["Total Sales"]       = high_risk["Total Sales"].map("${:,.0f}".format)
high_risk["Total Profit"]      = high_risk["Total Profit"].map("${:,.0f}".format)
high_risk["Return Rate"]       = high_risk["Return Rate"].map("{:.1%}".format)
high_risk["Churn Probability"] = high_risk["Churn Probability"].map("{:.1%}".format)

st.dataframe(high_risk, use_container_width=True, hide_index=True)

# ── Interactive predictor ──────────────────────────────────────────────────────
st.divider()
st.subheader("Predict Churn for a New Customer")

c1, c2, c3 = st.columns(3)
with c1:
    recency_cat   = st.selectbox("Recency (days since last order)", ["Muy_Bajo", "Bajo", "Medio", "Alto"],
                                  help="Muy_Bajo = very recent, Alto = long ago")
    frequency_cat = st.selectbox("Order Frequency", ["Bajo", "Medio", "Alto"],
                                  help="Bajo = few orders, Alto = many")
with c2:
    devolucion_cat = st.selectbox("Return Rate", ["Bajo", "Medio", "Alto"],
                                   help="Bajo = low returns, Alto = high returns")
    total_ventas   = st.number_input("Total Sales (USD)", min_value=0.0, value=5000.0, step=500.0)
with c3:
    total_ganancia = st.number_input("Total Profit (USD)", min_value=-50000.0, value=800.0, step=100.0)

if st.button("Predict", type="primary"):
    row = {col: 0 for col in model.feature_names_in_}
    row[f"Recencia_Cat_{recency_cat}"]      = 1
    row[f"Frecuencia_Cat_{frequency_cat}"]  = 1
    row[f"DevolucionTasa_Cat_{devolucion_cat}"] = 1
    row["Total_Ventas"]   = total_ventas
    row["Total_Ganancia"] = total_ganancia

    X_new  = pd.DataFrame([row])[model.feature_names_in_]
    prob   = model.predict_proba(X_new)[0, 1]
    label  = "High" if prob > 0.66 else ("Medium" if prob > 0.33 else "Low")
    colour = {"Low": "green", "Medium": "orange", "High": "red"}[label]

    st.markdown(
        f"**Churn Probability: :{colour}[{prob:.1%}]** — Risk Level: :{colour}[**{label}**]"
    )
