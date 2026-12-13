import streamlit as st
import pandas as pd
import plotly.express as px
from pathlib import Path

st.set_page_config(
    page_title="Nassau Candy | Profitability Dashboard",
    page_icon="🍬",
    layout="wide"
)

st.title("🍬 Nassau Candy Distributor")
st.subheader("Product Line Profitability & Margin Performance Analysis")
st.caption("Interactive business intelligence dashboard")

# -------------------- Data loading --------------------
uploaded_file = st.sidebar.file_uploader("Upload Nassau Candy CSV file", type=["csv"])

if uploaded_file is None:
    st.info("Upload your **Nassau Candy Distributor.csv** file in the left sidebar to begin.")
    st.markdown("""
    ### Dashboard sections
    - Executive overview
    - Product profitability and margin risk
    - Division performance
    - Factory performance
    - Geographic analysis
    - Monthly trends

    **Expected columns:** Order Date, Division, Region, State/Province, Product ID,
    Product Name, Sales, Units, Gross Profit and Cost.
    """)
    st.stop()

try:
    raw = pd.read_csv(uploaded_file)
except Exception as exc:
    st.error(f"Could not read the CSV file: {exc}")
    st.stop()

# Normalize headers to make common CSV naming variations work
def norm(text):
    return str(text).strip().lower().replace("_", " ").replace("-", " ")

normalized = {norm(c): c for c in raw.columns}

aliases = {
    "order date": ["order date", "date"],
    "division": ["division"],
    "region": ["region"],
    "state": ["state/province", "state", "province"],
    "product id": ["product id"],
    "product name": ["product name", "product"],
    "sales": ["sales", "revenue"],
    "units": ["units", "quantity"],
    "gross profit": ["gross profit", "gross profit "],
    "cost": ["cost", "total cost"],
    "order id": ["order id"],
    "ship mode": ["ship mode"],
    "city": ["city"],
}

rename = {}
for standard, options in aliases.items():
    for option in options:
        if option in normalized:
            rename[normalized[option]] = standard
            break

df = raw.rename(columns=rename).copy()

required = ["sales", "units", "division", "product name"]
missing = [c for c in required if c not in df.columns]
if missing:
    st.error("Missing required columns: " + ", ".join(missing))
    st.write("Columns found in your file:", list(raw.columns))
    st.stop()

# Numeric conversion
for col in ["sales", "units", "gross profit", "cost"]:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

if "gross profit" not in df.columns and "cost" in df.columns:
    df["gross profit"] = df["sales"] - df["cost"]
if "cost" not in df.columns and "gross profit" in df.columns:
    df["cost"] = df["sales"] - df["gross profit"]

for col in ["gross profit", "cost"]:
    if col not in df.columns:
        df[col] = 0

df["sales"] = df["sales"].fillna(0)
df["units"] = df["units"].fillna(0)
df["gross profit"] = df["gross profit"].fillna(0)
df["cost"] = df["cost"].fillna(0)

df["gross margin %"] = (df["gross profit"] / df["sales"].replace(0, pd.NA)) * 100
df["gross margin %"] = df["gross margin %"].fillna(0)
df["profit per unit"] = df["gross profit"] / df["units"].replace(0, pd.NA)
df["profit per unit"] = df["profit per unit"].fillna(0)

if "order date" in df.columns:
    df["order date"] = pd.to_datetime(df["order date"], errors="coerce")

# -------------------- Sidebar filters --------------------
st.sidebar.header("Dashboard Filters")
filtered = df.copy()

if "order date" in filtered.columns and filtered["order date"].notna().any():
    min_date = filtered["order date"].min().date()
    max_date = filtered["order date"].max().date()
    date_range = st.sidebar.date_input(
        "Order date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start, end = date_range
        filtered = filtered[
            filtered["order date"].between(
                pd.Timestamp(start), pd.Timestamp(end) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
            )
        ]

if "division" in filtered.columns:
    divisions = sorted(filtered["division"].dropna().astype(str).unique())
    selected_divisions = st.sidebar.multiselect("Division", divisions, default=divisions)
    filtered = filtered[filtered["division"].astype(str).isin(selected_divisions)]

product_search = st.sidebar.text_input("Search product")
if product_search:
    filtered = filtered[filtered["product name"].astype(str).str.contains(product_search, case=False, na=False)]

margin_threshold = st.sidebar.slider("Low-margin threshold (%)", 0, 100, 50)
if filtered.empty:
    st.warning("No records match the selected filters.")
    st.stop()

# -------------------- Aggregations --------------------
total_sales = filtered["sales"].sum()
total_cost = filtered["cost"].sum()
total_profit = filtered["gross profit"].sum()
total_units = filtered["units"].sum()
overall_margin = (total_profit / total_sales * 100) if total_sales else 0

product_group = ["product name"]
if "product id" in filtered.columns:
    product_group = ["product id", "product name"]

products = filtered.groupby(product_group, dropna=False).agg(
    Revenue=("sales", "sum"),
    Cost=("cost", "sum"),
    Gross_Profit=("gross profit", "sum"),
    Units=("units", "sum")
).reset_index()
products["Gross_Margin_%"] = products["Gross_Profit"].div(products["Revenue"].replace(0, pd.NA)).mul(100).fillna(0)
products["Profit_per_Unit"] = products["Gross_Profit"].div(products["Units"].replace(0, pd.NA)).fillna(0)
products = products.sort_values("Gross_Profit", ascending=False)

division = filtered.groupby("division", dropna=False).agg(
    Revenue=("sales", "sum"),
    Cost=("cost", "sum"),
    Gross_Profit=("gross profit", "sum"),
    Units=("units", "sum")
).reset_index()
division["Gross_Margin_%"] = division["Gross_Profit"].div(division["Revenue"].replace(0, pd.NA)).mul(100).fillna(0)

# -------------------- KPI row --------------------
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Revenue", f"${total_sales:,.2f}")
c2.metric("Cost", f"${total_cost:,.2f}")
c3.metric("Gross Profit", f"${total_profit:,.2f}")
c4.metric("Gross Margin", f"{overall_margin:.2f}%")
c5.metric("Units Sold", f"{total_units:,.0f}")

st.caption(f"Showing {len(filtered):,} rows from {len(df):,} total records.")

# -------------------- Tabs --------------------
overview, product_tab, division_tab, factory_tab, geography_tab, trends_tab, risk_tab = st.tabs([
    "Executive Overview", "Product Analysis", "Division Analysis",
    "Factory Analysis", "Geography", "Monthly Trends", "Margin Risk"
])

with overview:
    st.subheader("Revenue, Cost and Gross Profit")
    totals = pd.DataFrame({
        "Metric": ["Revenue", "Cost", "Gross Profit"],
        "Amount": [total_sales, total_cost, total_profit]
    })
    st.plotly_chart(px.bar(totals, x="Metric", y="Amount", title="Business Financial Summary",
                           text_auto=".2s"), use_container_width=True)
    left, right = st.columns(2)
    with left:
        st.plotly_chart(px.bar(division, x="division", y="Revenue",
                               title="Revenue by Division", text_auto=".2s"), use_container_width=True)
    with right:
        st.plotly_chart(px.bar(division, x="division", y="Gross_Profit",
                               title="Gross Profit by Division", text_auto=".2s"), use_container_width=True)
    st.subheader("Division Summary")
    st.dataframe(division, use_container_width=True, hide_index=True)

with product_tab:
    st.subheader("Product Profitability")
    top_n = st.slider("Number of products to display", 3, min(20, max(3, len(products))), min(10, max(3, len(products))))
    left, right = st.columns(2)
    with left:
        st.plotly_chart(px.bar(products.head(top_n), x="Gross_Profit", y="product name",
                               orientation="h", title="Top Products by Gross Profit",
                               text_auto=".2s"), use_container_width=True)
    with right:
        st.plotly_chart(px.bar(products.sort_values("Gross_Margin_%", ascending=False).head(top_n),
                               x="Gross_Margin_%", y="product name", orientation="h",
                               title="Top Products by Gross Margin (%)"), use_container_width=True)
    st.dataframe(products, use_container_width=True, hide_index=True)

with division_tab:
    st.subheader("Division Performance")
    st.plotly_chart(px.bar(division, x="division", y=["Revenue", "Cost", "Gross_Profit"],
                           barmode="group", title="Revenue, Cost and Profit by Division"),
                    use_container_width=True)
    st.plotly_chart(px.bar(division, x="division", y="Gross_Margin_%",
                           title="Gross Margin by Division"), use_container_width=True)
    st.dataframe(division, use_container_width=True, hide_index=True)

with factory_tab:
    st.subheader("Factory Performance")
    factory_map = {
        "Wonka Bar - Nutty Crunch Surprise": "Lot's O' Nuts",
        "Wonka Bar - Fudge Mallows": "Lot's O' Nuts",
        "Wonka Bar -Scrumdiddlyumptious": "Lot's O' Nuts",
        "Wonka Bar - Milk Chocolate": "Wicked Choccy's",
        "Wonka Bar - Triple Dazzle Caramel": "Wicked Choccy's",
        "Laffy Taffy": "Sugar Shack",
        "SweeTARTS": "Sugar Shack",
        "Nerds": "Sugar Shack",
        "Fun Dip": "Sugar Shack",
        "Fizzy Lifting Drinks": "Sugar Shack",
        "Everlasting Gobstopper": "Secret Factory",
        "Hair Toffee": "The Other Factory",
        "Lickable Wallpaper": "Secret Factory",
        "Wonka Gum": "Secret Factory",
        "Kazookles": "The Other Factory",
    }
    factory_coords = {
        "Lot's O' Nuts": (32.881893, -111.768036),
        "Wicked Choccy's": (32.076176, -81.088371),
        "Sugar Shack": (48.11914, -96.18115),
        "Secret Factory": (41.446333, -90.565487),
        "The Other Factory": (35.1175, -89.971107),
    }
    factory_data = filtered.copy()
    factory_data["Factory"] = factory_data["product name"].map(factory_map).fillna("Unmapped")
    factory_summary = factory_data.groupby("Factory").agg(
        Revenue=("sales", "sum"), Cost=("cost", "sum"),
        Gross_Profit=("gross profit", "sum"), Units=("units", "sum")
    ).reset_index()
    factory_summary["Gross_Margin_%"] = factory_summary["Gross_Profit"].div(
        factory_summary["Revenue"].replace(0, pd.NA)).mul(100).fillna(0)
    st.plotly_chart(px.bar(factory_summary, x="Factory", y="Gross_Profit",
                           title="Gross Profit by Factory", text_auto=".2s"),
                    use_container_width=True)
    coords = factory_summary[factory_summary["Factory"].isin(factory_coords)].copy()
    if not coords.empty:
        coords["Latitude"] = coords["Factory"].map(lambda x: factory_coords[x][0])
        coords["Longitude"] = coords["Factory"].map(lambda x: factory_coords[x][1])
        st.map(coords.rename(columns={"Latitude": "lat", "Longitude": "lon"}), latitude="lat", longitude="lon", size="Gross_Profit")
    st.dataframe(factory_summary, use_container_width=True, hide_index=True)
    if (factory_data["Factory"] == "Unmapped").any():
        st.info("Some product names did not match the supplied factory mapping. Review the Unmapped category.")

with geography_tab:
    st.subheader("Geographic Performance")
    if "state" in filtered.columns:
        geo = filtered.groupby("state", dropna=False).agg(
            Revenue=("sales", "sum"), Gross_Profit=("gross profit", "sum"),
            Units=("units", "sum")
        ).reset_index().sort_values("Revenue", ascending=False)
        st.plotly_chart(px.bar(geo.head(15), x="state", y="Revenue",
                               title="Top 15 States/Provinces by Revenue"), use_container_width=True)
        st.dataframe(geo, use_container_width=True, hide_index=True)
    elif "region" in filtered.columns:
        geo = filtered.groupby("region").agg(Revenue=("sales", "sum"),
                                              Gross_Profit=("gross profit", "sum")).reset_index()
        st.dataframe(geo, use_container_width=True, hide_index=True)
    else:
        st.info("No State/Province or Region column was found.")

with trends_tab:
    st.subheader("Monthly Revenue and Profit Trends")
    if "order date" in filtered.columns and filtered["order date"].notna().any():
        monthly_source = filtered.dropna(subset=["order date"]).copy()
        monthly_source["Month"] = monthly_source["order date"].dt.to_period("M").dt.to_timestamp()
        monthly = monthly_source.groupby("Month").agg(
            Revenue=("sales", "sum"), Gross_Profit=("gross profit", "sum"),
            Cost=("cost", "sum")
        ).reset_index()
        monthly["Gross_Margin_%"] = monthly["Gross_Profit"].div(
            monthly["Revenue"].replace(0, pd.NA)).mul(100).fillna(0)
        st.plotly_chart(px.line(monthly, x="Month", y=["Revenue", "Gross_Profit"],
                                markers=True, title="Monthly Revenue and Gross Profit"),
                        use_container_width=True)
        st.plotly_chart(px.line(monthly, x="Month", y="Gross_Margin_%",
                                markers=True, title="Monthly Gross Margin (%)"),
                        use_container_width=True)
        st.dataframe(monthly, use_container_width=True, hide_index=True)
    else:
        st.info("A valid Order Date column is required for monthly trends.")

with risk_tab:
    st.subheader("Margin Risk Analysis")
    risk = products.copy()
    risk["Risk_Status"] = risk["Gross_Margin_%"].apply(
        lambda x: "Low Margin / Review" if x < margin_threshold else "Healthy Margin"
    )
    low_margin = risk[risk["Gross_Margin_%"] < margin_threshold]
    k1, k2 = st.columns(2)
    k1.metric("Products below threshold", len(low_margin))
    k2.metric("Revenue from low-margin products", f"${low_margin['Revenue'].sum():,.2f}")
    st.plotly_chart(px.scatter(risk, x="Revenue", y="Gross_Margin_%",
                               size="Units", hover_name="product name",
                               color="Risk_Status", title="Product Revenue vs Gross Margin"),
                    use_container_width=True)
    st.dataframe(risk.sort_values("Gross_Margin_%"), use_container_width=True, hide_index=True)

# -------------------- Downloads --------------------
st.sidebar.divider()
st.sidebar.subheader("Download filtered data")
st.sidebar.download_button(
    "Download filtered records (CSV)",
    data=filtered.to_csv(index=False).encode("utf-8"),
    file_name="nassau_filtered_data.csv",
    mime="text/csv"
)
st.sidebar.download_button(
    "Download product analysis (CSV)",
    data=products.to_csv(index=False).encode("utf-8"),
    file_name="nassau_product_analysis.csv",
    mime="text/csv"
)
