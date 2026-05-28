import pandas as pd
import streamlit as st

DATA_PATH = "data/supertienda.xlsx"

COLUMN_MAP = {
    "Id. de la fila": "row_id",
    "Id. del pedido": "order_id",
    "Fecha del pedido": "order_date",
    "Fecha de envío": "ship_date",
    "Método de envío": "ship_mode",
    "Id. del cliente": "customer_id",
    "Nombre del cliente": "customer_name",
    "Segmento": "segment",
    "Ciudad": "city",
    "Provincia/Estado/Departamento": "state",
    "País/Región": "country",
    "Región": "region",
    "Id. del producto": "product_id",
    "Categoría": "category",
    "Subcategoría": "subcategory",
    "Nombre del producto": "product_name",
    "Ventas": "sales",
    "Cantidad": "quantity",
    "Descuento": "discount",
    "Ganancia": "profit",
    "Devuelto": "returned",
    "Gerente regional": "regional_manager",
}


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_excel(DATA_PATH)
    df = df.rename(columns=COLUMN_MAP)

    df["order_date"] = pd.to_datetime(df["order_date"])
    df["ship_date"] = pd.to_datetime(df["ship_date"])

    df["returned"] = df["returned"].str.strip().str.lower() == "sí"

    df["year"] = df["order_date"].dt.year
    df["month"] = df["order_date"].dt.to_period("M").astype(str)
    df["profit_margin"] = (df["profit"] / df["sales"].replace(0, pd.NA)).fillna(0)

    return df
