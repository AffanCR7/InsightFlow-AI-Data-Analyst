
import pandas as pd
from pathlib import Path

# 1. Load cleaned sales dataset
df = pd.read_csv(
    "data/processed/online_retail_sales.csv",
    dtype={
        "InvoiceNo": "string",
        "StockCode": "string"
    },
    parse_dates=["InvoiceDate"],
    low_memory=False
)

print("Dataset Loaded Successfully")
print("Total Records:", len(df))


# 2. BUSINESS KPIs

total_revenue = df["Revenue"].sum()

total_orders = df["InvoiceNo"].nunique()

total_customers = df["CustomerID"].nunique()

total_units_sold = df["Quantity"].sum()

# Average Order Value:
# First calculate revenue for each invoice,
# then calculate the average of invoice revenues.

invoice_revenue = df.groupby("InvoiceNo")["Revenue"].sum()

average_order_value = invoice_revenue.mean()


print("\n========== BUSINESS KPIs ==========")

print("Total Revenue:", round(total_revenue, 2))
print("Total Orders:", total_orders)
print("Unique Customers:", total_customers)
print("Total Units Sold:", total_units_sold)
print("Average Order Value:", round(average_order_value, 2))


# 3. TOP 10 PRODUCTS BY REVENUE

top_products = (
    df.groupby(
        ["StockCode", "Description"],
        dropna=False
    )["Revenue"]
    .sum()
    .sort_values(ascending=False)
    .head(10)
    .reset_index()
)

print("\n========== TOP 10 PRODUCTS ==========")
print(top_products)


# 4. COUNTRY-WISE REVENUE

country_revenue = (
    df.groupby("Country")["Revenue"]
    .sum()
    .sort_values(ascending=False)
    .reset_index()
)

print("\n========== COUNTRY-WISE REVENUE ==========")
print(country_revenue.head(10))


# 5. MONTHLY REVENUE TREND

df["Month"] = df["InvoiceDate"].dt.to_period("M").astype(str)

monthly_revenue = (
    df.groupby("Month")["Revenue"]
    .sum()
    .reset_index()
)

print("\n========== MONTHLY REVENUE ==========")
print(monthly_revenue)


# 6. SAVE EDA REPORTS

Path("reports").mkdir(exist_ok=True)

kpi_summary = pd.DataFrame({
    "Metric": [
        "Total Revenue",
        "Total Orders",
        "Unique Customers",
        "Total Units Sold",
        "Average Order Value"
    ],
    "Value": [
        total_revenue,
        total_orders,
        total_customers,
        total_units_sold,
        average_order_value
    ]
})

kpi_summary.to_csv("reports/kpi_summary.csv", index=False)

top_products.to_csv(
    "reports/top_products.csv", index=False
)

country_revenue.to_csv(
    "reports/country_revenue.csv", index=False
)

monthly_revenue.to_csv(
    "reports/monthly_revenue.csv", index=False
)

print("\nAll EDA reports saved successfully!")
