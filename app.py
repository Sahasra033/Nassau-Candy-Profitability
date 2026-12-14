import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# ---------------------------------------------------------
# PAGE CONFIGURATION
# ---------------------------------------------------------
st.set_page_config(
    page_title="Nassau Candy Profitability Dashboard",
    page_icon="🍫",
    layout="wide"
)

# ---------------------------------------------------------
# LOAD DATA
# Keep the CSV in the same GitHub folder as this app.py file.
# ---------------------------------------------------------
@st.cache_data
def load_data():
    data = pd.read_csv("Nassau Candy Distributor.csv")

    required_columns = [
        "Order Date", "Ship Date", "Division", "Region",
        "Product ID", "Product Name", "Sales", "Units",
        "Gross Profit", "Cost"
    ]
    missing_columns = [col for col in required_columns if col not in data.columns]
    if missing_columns:
        raise ValueError(
            "The CSV is missing required columns: " + ", ".join(missing_columns)
        )

    data["Order Date"] = pd.to_datetime(
        data["Order Date"], format="%d-%m-%Y", errors="coerce"
    )
    data["Ship Date"] = pd.to_datetime(
        data["Ship Date"], format="%d-%m-%Y", errors="coerce"
    )

    numeric_columns = ["Sales", "Units", "Gross Profit", "Cost"]
    for col in numeric_columns:
        data[col] = pd.to_numeric(data[col], errors="coerce")

    data = data.dropna(
        subset=["Order Date", "Division", "Region", "Product Name",
                "Sales", "Units", "Gross Profit", "Cost"]
    ).copy()

    return data


st.title("🍫 Nassau Candy Distributor")
st.subheader("Product Line Profitability & Margin Performance")
st.caption("Interactive Business Intelligence Dashboard")

try:
    df = load_data()
except Exception as error:
    st.error(f"Could not load the dataset: {error}")
    st.info(
        "Check that 'Nassau Candy Distributor.csv' is uploaded to the "
        "same GitHub repository folder as app.py."
    )
    st.stop()

if df.empty:
    st.error("The dataset contains no valid records after data cleaning.")
    st.stop()

# ---------------------------------------------------------
# SIDEBAR FILTERS
# ---------------------------------------------------------
st.sidebar.header("Dashboard Filters")

min_date = df["Order Date"].min().date()
max_date = df["Order Date"].max().date()

date_range = st.sidebar.date_input(
    "Order Date Range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date
)

divisions = sorted(df["Division"].dropna().unique().tolist())
selected_divisions = st.sidebar.multiselect(
    "Select Division",
    options=divisions,
    default=divisions
)

product_search = st.sidebar.text_input("Search Product").strip()

margin_threshold = st.sidebar.slider(
    "Minimum Gross Margin (%) for Product Views",
    min_value=0.0,
    max_value=100.0,
    value=0.0,
    step=1.0
)

# Handle both a date range and a single selected date.
if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = date_range
    end_date = date_range

filtered_df = df[
    (df["Order Date"].dt.date >= start_date) &
    (df["Order Date"].dt.date <= end_date) &
    (df["Division"].isin(selected_divisions))
].copy()

if product_search:
    filtered_df = filtered_df[
        filtered_df["Product Name"].str.contains(
            product_search, case=False, na=False
        )
    ].copy()

if filtered_df.empty:
    st.warning("No records match the selected filters. Change the filters and try again.")
    st.stop()

# ---------------------------------------------------------
# CALCULATE OVERALL KPIs FROM TRANSACTION FILTERS
# ---------------------------------------------------------
total_sales = filtered_df["Sales"].sum()
total_profit = filtered_df["Gross Profit"].sum()
total_cost = filtered_df["Cost"].sum()
total_units = filtered_df["Units"].sum()

overall_margin = (total_profit / total_sales * 100) if total_sales else 0.0

st.header("Business Overview")
k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Revenue", f"${total_sales:,.2f}")
k2.metric("Gross Profit", f"${total_profit:,.2f}")
k3.metric("Gross Margin", f"{overall_margin:.2f}%")
k4.metric("Units Sold", f"{total_units:,.0f}")

st.caption(
    "KPIs reflect the selected date, division and product-search filters. "
    "The minimum margin slider applies to product-level views below."
)
st.divider()

# ---------------------------------------------------------
# PRODUCT-LEVEL ANALYSIS
# ---------------------------------------------------------
product = filtered_df.groupby(
    ["Product ID", "Product Name", "Division"], dropna=False
).agg(
    Total_Sales=("Sales", "sum"),
    Total_Profit=("Gross Profit", "sum"),
    Total_Cost=("Cost", "sum"),
    Total_Units=("Units", "sum")
).reset_index()

product["Gross Margin (%)"] = np.where(
    product["Total_Sales"] != 0,
    product["Total_Profit"] / product["Total_Sales"] * 100,
    0
)
product["Cost-to-Sales (%)"] = np.where(
    product["Total_Sales"] != 0,
    product["Total_Cost"] / product["Total_Sales"] * 100,
    0
)
product["Profit per Unit"] = np.where(
    product["Total_Units"] != 0,
    product["Total_Profit"] / product["Total_Units"],
    0
)
product["Revenue Contribution (%)"] = (
    product["Total_Sales"] / total_sales * 100 if total_sales else 0
)
product["Profit Contribution (%)"] = (
    product["Total_Profit"] / total_profit * 100 if total_profit else 0
)

median_sales = product["Total_Sales"].median()
median_profit = product["Total_Profit"].median()
median_margin = product["Gross Margin (%)"].median()

def classify_product(row):
    if (row["Total_Profit"] >= median_profit and
            row["Gross Margin (%)"] >= median_margin):
        return "High-Profit & High-Margin"
    elif (row["Total_Sales"] >= median_sales and
          row["Gross Margin (%)"] < median_margin):
        return "High-Sales & Low-Margin"
    elif (row["Total_Sales"] < median_sales and
          row["Total_Profit"] < median_profit):
        return "Low-Sales & Low-Profit"
    return "Other Products"

product["Product Category"] = product.apply(classify_product, axis=1)

def recommend_product(row):
    if row["Gross Margin (%)"] < 20:
        return "Urgent pricing and supplier-cost review"
    if row["Product Category"] == "High-Profit & High-Margin":
        return "Protect product performance and maintain quality"
    if row["Product Category"] == "High-Sales & Low-Margin":
        return "Review pricing and identify cost optimization opportunities"
    if row["Product Category"] == "Low-Sales & Low-Profit":
        if row["Gross Margin (%)"] < 50:
            return "Review demand, pricing and product viability"
        return "Improve sales through targeted promotion"
    return "Monitor product performance"

product["Business Recommendation"] = product.apply(recommend_product, axis=1)

product_view = product[
    product["Gross Margin (%)"] >= margin_threshold
].copy()


# ---------------------------------------------------------
# EXECUTIVE SUMMARY
# ---------------------------------------------------------

st.header("Executive Summary")

st.write(
    "This dashboard analyzes product profitability, revenue "
    "concentration, division performance, regional contribution "
    "and cost efficiency for Nassau Candy Distributor."
)

# Main business KPIs
total_revenue = filtered_df["Sales"].sum()
total_profit = filtered_df["Gross Profit"].sum()
total_cost = filtered_df["Cost"].sum()

overall_margin = (
    total_profit / total_revenue * 100
    if total_revenue > 0 else 0
)

# Product-level summary
summary_product = filtered_df.groupby("Product Name").agg(
    Revenue=("Sales", "sum"),
    Profit=("Gross Profit", "sum")
).reset_index()

top_product = (
    summary_product.loc[summary_product["Profit"].idxmax()]
    if not summary_product.empty else None
)

# Division-level summary
summary_division = filtered_df.groupby("Division").agg(
    Revenue=("Sales", "sum"),
    Profit=("Gross Profit", "sum")
).reset_index()

top_division = (
    summary_division.loc[summary_division["Profit"].idxmax()]
    if not summary_division.empty else None
)

col1, col2, col3 = st.columns(3)

col1.metric("Total Revenue", f"${total_revenue:,.2f}")
col2.metric("Gross Profit", f"${total_profit:,.2f}")
col3.metric("Overall Gross Margin", f"{overall_margin:.2f}%")

st.subheader("Key Business Findings")

if top_product is not None:
    st.markdown(
        f"- **Top Profit-Generating Product:** "
        f"{top_product['Product Name']} "
        f"(Gross Profit: ${top_product['Profit']:,.2f})"
    )

if top_division is not None:
    st.markdown(
        f"- **Most Profitable Division:** "
        f"{top_division['Division']} "
        f"(Gross Profit: ${top_division['Profit']:,.2f})"
    )

st.markdown(
    f"- **Total Cost:** ${total_cost:,.2f}"
)

st.markdown(
    f"- **Products Analyzed:** {len(summary_product)}"
)

st.caption(
    "All figures update dynamically based on the selected dashboard filters."
)

st.divider()


# ---------------------------------------------------------
# 1. PRODUCT PROFITABILITY
# ---------------------------------------------------------
st.header("1. Product Profitability")

if product_view.empty:
    st.info("No products meet the selected minimum gross margin.")
else:
    product_sorted = product_view.sort_values("Total_Profit", ascending=False)

    fig = px.bar(
        product_sorted,
        x="Product Name",
        y="Total_Profit",
        color="Division",
        hover_data=["Gross Margin (%)", "Total_Sales", "Total_Units"],
        title="Gross Profit by Product"
    )
    fig.update_layout(xaxis_title="Product", yaxis_title="Gross Profit ($)")
    st.plotly_chart(fig, use_container_width=True)

    display_columns = [
        "Product Name", "Division", "Total_Sales", "Total_Profit",
        "Total_Cost", "Total_Units", "Gross Margin (%)",
        "Profit per Unit", "Revenue Contribution (%)",
        "Profit Contribution (%)", "Product Category"
    ]
    st.dataframe(
        product_sorted[display_columns].round(2),
        use_container_width=True,
        hide_index=True
    )

st.divider()

# ---------------------------------------------------------
# 2. DIVISION PERFORMANCE
# ---------------------------------------------------------
st.header("2. Division Performance")

division = filtered_df.groupby("Division").agg(
    Revenue=("Sales", "sum"),
    Gross_Profit=("Gross Profit", "sum"),
    Cost=("Cost", "sum"),
    Units=("Units", "sum")
).reset_index()

division["Gross Margin (%)"] = np.where(
    division["Revenue"] != 0,
    division["Gross_Profit"] / division["Revenue"] * 100,
    0
)

col1, col2 = st.columns(2)

with col1:
    fig_division = px.bar(
        division,
        x="Division",
        y=["Revenue", "Gross_Profit"],
        barmode="group",
        title="Revenue vs Gross Profit by Division"
    )
    st.plotly_chart(fig_division, use_container_width=True)

with col2:
    fig_margin = px.bar(
        division,
        x="Division",
        y="Gross Margin (%)",
        color="Division",
        title="Gross Margin by Division"
    )
    st.plotly_chart(fig_margin, use_container_width=True)

st.dataframe(division.round(2), use_container_width=True, hide_index=True)

st.divider()

# ---------------------------------------------------------
# 3. COST AND MARGIN DIAGNOSTICS
# ---------------------------------------------------------
st.header("3. Cost and Margin Diagnostics")

if product_view.empty:
    st.info("No products available for cost and margin diagnostics.")
else:
    fig_cost = px.scatter(
        product_view,
        x="Cost-to-Sales (%)",
        y="Gross Margin (%)",
        size="Total_Sales",
        color="Division",
        hover_name="Product Name",
        hover_data=["Total_Cost", "Total_Profit"],
        title="Cost Burden vs Gross Margin"
    )
    st.plotly_chart(fig_cost, use_container_width=True)

    st.subheader("Products with the Highest Cost-to-Sales Ratio")
    st.dataframe(
        product_view.sort_values("Cost-to-Sales (%)", ascending=False)[
            ["Product Name", "Total_Sales", "Total_Cost",
             "Gross Margin (%)", "Cost-to-Sales (%)"]
        ].head(10).round(2),
        use_container_width=True,
        hide_index=True
    )

st.divider()

# ---------------------------------------------------------
# 4. PROFIT CONCENTRATION / PARETO ANALYSIS
# ---------------------------------------------------------
st.header("4. Profit Concentration Analysis")

pareto = product.sort_values("Total_Profit", ascending=False).copy()

if not pareto.empty and pareto["Total_Profit"].sum() > 0:
    pareto["Cumulative Profit (%)"] = (
        pareto["Total_Profit"].cumsum() /
        pareto["Total_Profit"].sum() * 100
    )

    fig_pareto = px.bar(
        pareto,
        x="Product Name",
        y="Total_Profit",
        title="Gross Profit by Product"
    )
    fig_pareto.add_scatter(
        x=pareto["Product Name"],
        y=pareto["Cumulative Profit (%)"],
        mode="lines+markers",
        name="Cumulative Gross Profit (%)",
        yaxis="y2"
    )
    fig_pareto.update_layout(
        yaxis=dict(title="Gross Profit ($)"),
        yaxis2=dict(
            title="Cumulative Gross Profit (%)",
            overlaying="y",
            side="right",
            range=[0, 110]
        )
    )
    st.plotly_chart(fig_pareto, use_container_width=True)

    products_to_80 = int(
        (pareto["Cumulative Profit (%)"] < 80).sum() + 1
    )
    st.metric(
        "Products needed to reach at least 80% of gross profit",
        products_to_80
    )
    st.dataframe(
        pareto[
            ["Product Name", "Total_Profit", "Profit Contribution (%)",
             "Cumulative Profit (%)"]
        ].round(2),
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("There is no positive gross profit in the selected data for Pareto analysis.")

st.divider()


# ---------------------------------------------------------
# 5. REVENUE PARETO ANALYSIS
# ---------------------------------------------------------

st.subheader("5. Revenue Concentration Analysis")

revenue_pareto = product.sort_values(
    "Total_Sales", ascending=False
).copy()

if not revenue_pareto.empty and revenue_pareto["Total_Sales"].sum() > 0:

    revenue_pareto["Cumulative Revenue (%)"] = (
        revenue_pareto["Total_Sales"].cumsum()
        / revenue_pareto["Total_Sales"].sum()
        * 100
    )

    fig_revenue_pareto = px.bar(
        revenue_pareto,
        x="Product Name",
        y="Total_Sales",
        title="Revenue Contribution by Product"
    )

    fig_revenue_pareto.add_scatter(
        x=revenue_pareto["Product Name"],
        y=revenue_pareto["Cumulative Revenue (%)"],
        mode="lines+markers",
        name="Cumulative Revenue (%)",
        yaxis="y2"
    )

    fig_revenue_pareto.update_layout(
        yaxis=dict(title="Revenue ($)"),
        yaxis2=dict(
            title="Cumulative Revenue (%)",
            overlaying="y",
            side="right",
            range=[0, 110]
        )
    )

    st.plotly_chart(
        fig_revenue_pareto,
        use_container_width=True
    )

    products_to_80_revenue = int(
        (revenue_pareto["Cumulative Revenue (%)"] < 80).sum() + 1
    )

    st.metric(
        "Products needed to reach at least 80% of revenue",
        products_to_80_revenue
    )

    st.dataframe(
        revenue_pareto[
            [
                "Product Name",
                "Total_Sales",
                "Revenue Contribution (%)",
                "Cumulative Revenue (%)"
            ]
        ].round(2),
        use_container_width=True,
        hide_index=True
    )

else:
    st.info("No positive revenue available for Pareto analysis.")



# ---------------------------------------------------------
# 6. REGIONAL PERFORMANCE
# ---------------------------------------------------------
st.header("6. Regional Performance")

region = filtered_df.groupby("Region").agg(
    Revenue=("Sales", "sum"),
    Gross_Profit=("Gross Profit", "sum"),
    Cost=("Cost", "sum"),
    Units=("Units", "sum")
).reset_index()

region["Gross Margin (%)"] = np.where(
    region["Revenue"] != 0,
    region["Gross_Profit"] / region["Revenue"] * 100,
    0
)

fig_region = px.bar(
    region,
    x="Region",
    y="Revenue",
    color="Region",
    title="Revenue by Region"
)
st.plotly_chart(fig_region, use_container_width=True)
st.dataframe(region.round(2), use_container_width=True, hide_index=True)

st.divider()


# ---------------------------------------------------------
# 7. STATE-WISE PERFORMANCE
# ---------------------------------------------------------

st.header("7. State-wise Performance")

state = filtered_df.groupby("State/Province").agg(
    Revenue=("Sales", "sum"),
    Gross_Profit=("Gross Profit", "sum"),
    Cost=("Cost", "sum"),
    Units=("Units", "sum")
).reset_index()

state["Gross Margin (%)"] = np.where(
    state["Revenue"] != 0,
    state["Gross_Profit"] / state["Revenue"] * 100,
    0
)

state["Revenue Contribution (%)"] = (
    state["Revenue"] / state["Revenue"].sum() * 100
)

col1, col2 = st.columns(2)

with col1:
    st.subheader("Top 5 States by Revenue")
    top_states = state.nlargest(5, "Revenue")

    fig_top = px.bar(
        top_states.sort_values("Revenue"),
        x="Revenue",
        y="State/Province",
        orientation="h",
        title="Top 5 States by Revenue"
    )
    st.plotly_chart(fig_top, use_container_width=True)

with col2:
    st.subheader("Bottom 5 States by Revenue")
    bottom_states = state.nsmallest(5, "Revenue")

    fig_bottom = px.bar(
        bottom_states.sort_values("Revenue"),
        x="Revenue",
        y="State/Province",
        orientation="h",
        title="Bottom 5 States by Revenue"
    )
    st.plotly_chart(fig_bottom, use_container_width=True)

st.subheader("Complete State-wise Performance")

st.dataframe(
    state.sort_values("Revenue", ascending=False).round(2),
    use_container_width=True,
    hide_index=True
)

st.divider()


# ---------------------------------------------------------
# 8. BUSINESS RECOMMENDATIONS
# ---------------------------------------------------------
st.header("8. Business Recommendations")

recommendation_view = product_view.sort_values(
    "Total_Profit", ascending=False
)

if recommendation_view.empty:
    st.info("No products meet the selected minimum gross margin.")
else:
    st.dataframe(
        recommendation_view[
            ["Product Name", "Total_Sales", "Total_Profit",
             "Gross Margin (%)", "Product Category",
             "Business Recommendation"]
        ].round(2),
        use_container_width=True,
        hide_index=True
    )


# ---------------------------------------------------------
# 9. MONTHLY MARGIN STABILITY ANALYSIS
# ---------------------------------------------------------

st.divider()
st.header("9. Monthly Margin Stability Analysis")

st.caption(
    "Measures how much each product's gross margin changes "
    "from month to month. Lower standard deviation indicates "
    "more consistent margins."
)

# Create monthly product-level sales and profit
monthly_product = filtered_df.copy()

monthly_product["Month"] = (
    monthly_product["Order Date"]
    .dt.to_period("M")
    .dt.to_timestamp()
)

monthly_summary = monthly_product.groupby(
    ["Product Name", "Month"]
).agg(
    Monthly_Revenue=("Sales", "sum"),
    Monthly_Profit=("Gross Profit", "sum")
).reset_index()

# Calculate monthly gross margin
monthly_summary["Monthly Gross Margin (%)"] = np.where(
    monthly_summary["Monthly_Revenue"] > 0,
    monthly_summary["Monthly_Profit"]
    / monthly_summary["Monthly_Revenue"] * 100,
    np.nan
)

# Calculate margin volatility for each product
margin_stability = monthly_summary.groupby(
    "Product Name"
).agg(
    Average_Monthly_Margin=("Monthly Gross Margin (%)", "mean"),
    Margin_Std_Dev=("Monthly Gross Margin (%)", "std"),
    Months_Observed=("Month", "nunique")
).reset_index()

# Use zero volatility for products observed in only one month
margin_stability["Margin_Std_Dev"] = (
    margin_stability["Margin_Std_Dev"].fillna(0)
)

margin_stability = margin_stability.sort_values(
    "Margin_Std_Dev", ascending=True
)

# KPI
average_volatility = margin_stability[
    "Margin_Std_Dev"
].mean()

k1, k2 = st.columns(2)

k1.metric(
    "Average Margin Volatility",
    f"{average_volatility:.4f} percentage points"
)

k2.metric(
    "Products Analyzed",
    margin_stability["Product Name"].nunique()
)

# Monthly margin trend
st.subheader("Monthly Gross Margin Trend")

fig_stability = px.line(
    monthly_summary,
    x="Month",
    y="Monthly Gross Margin (%)",
    color="Product Name",
    markers=True,
    title="Monthly Gross Margin by Product"
)

st.plotly_chart(
    fig_stability,
    use_container_width=True
)

# Stability table
st.subheader("Product-wise Margin Stability")

st.dataframe(
    margin_stability.rename(columns={
        "Average_Monthly_Margin": "Average Monthly Margin (%)",
        "Margin_Std_Dev": "Margin Standard Deviation (pp)",
        "Months_Observed": "Months Observed"
    }).round(3),
    use_container_width=True,
    hide_index=True
)

st.caption(
    "A lower standard deviation indicates more stable monthly "
    "gross margins. This is a historical measure, not a guarantee "
    "of future margin stability."
)


# ---------------------------------------------------------
# 10. DATA QUALITY NOTES
# ---------------------------------------------------------
st.divider()
st.subheader("10. Data Quality Notes")

shipping_days = (df["Ship Date"] - df["Order Date"]).dt.days
valid_shipping_days = shipping_days.dropna()

if not valid_shipping_days.empty:
    min_shipping = int(valid_shipping_days.min())
    max_shipping = int(valid_shipping_days.max())
    st.warning(
        f"The source data contains unusually long shipping durations "
        f"({min_shipping} to {max_shipping} days). Validate the source dates "
        f"before using shipping duration for operational decisions."
    )

st.caption(
    "Gross profit is not net profit. Operating expenses, taxes, freight "
    "and other overhead costs are not included in this analysis."
)
st.caption("Developed as a Product Line Profitability & Margin Performance Analysis.")
