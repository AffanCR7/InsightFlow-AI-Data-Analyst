
import pandas as pd
import plotly.express as px

from pathlib import Path
from sqlalchemy import text

from database.db_connection import engine


# Create output directory
OUTPUT_DIR = Path("reports/visualizations")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Execute SQL and return DataFrame
def fetch_data(query):

    with engine.connect() as connection:
        return pd.read_sql_query(
            text(query),
            connection
        )


# 1. Monthly revenue chart
def create_monthly_revenue_chart():

    query = """
        SELECT
            DATE_FORMAT(InvoiceDate, '%Y-%m') AS Month,
            SUM(Revenue) AS Total_Revenue
        FROM online_retail
        GROUP BY DATE_FORMAT(InvoiceDate, '%Y-%m')
        ORDER BY Month;
    """

    df = fetch_data(query)

    df["Total_Revenue"] = pd.to_numeric(
        df["Total_Revenue"]
    )

    fig = px.line(
        df,
        x="Month",
        y="Total_Revenue",
        markers=True,
        title="Monthly Revenue Trend"
    )

    fig.write_html(
        OUTPUT_DIR / "monthly_revenue.html"
    )

    print("Monthly revenue chart created!")


# 2. Top 10 products chart
def create_top_products_chart():

    query = """
        SELECT
            MIN(StockCode) AS StockCode,
            MIN(Description) AS Description,
            SUM(Revenue) AS Total_Revenue
        FROM online_retail
        GROUP BY
            HEX(StockCode),
            HEX(Description)
        ORDER BY Total_Revenue DESC
        LIMIT 10;
    """

    df = fetch_data(query)

    df["Total_Revenue"] = pd.to_numeric(
        df["Total_Revenue"]
    )

    df["Product"] = (
        df["Description"].fillna("Unknown")
        + " (" + df["StockCode"].fillna("Unknown") + ")"
    )

    df = df.sort_values("Total_Revenue")

    fig = px.bar(
        df,
        x="Total_Revenue",
        y="Product",
        orientation="h",
        title="Top 10 Products by Revenue"
    )

    fig.write_html(
        OUTPUT_DIR / "top_products.html"
    )

    print("Top products chart created!")


# 3. Country revenue chart
def create_country_revenue_chart():

    query = """
        SELECT
            MIN(Country) AS Country,
            SUM(Revenue) AS Total_Revenue
        FROM online_retail
        GROUP BY HEX(Country)
        ORDER BY Total_Revenue DESC
        LIMIT 10;
    """

    df = fetch_data(query)

    df["Total_Revenue"] = pd.to_numeric(
        df["Total_Revenue"]
    )

    fig = px.bar(
        df,
        x="Country",
        y="Total_Revenue",
        title="Top 10 Countries by Revenue"
    )

    fig.write_html(
        OUTPUT_DIR / "country_revenue.html"
    )

    print("Country revenue chart created!")


# 4. Revenue distribution histogram
def create_revenue_distribution_chart():

    query = """
        SELECT Revenue
        FROM online_retail;
    """

    df = fetch_data(query)

    df["Revenue"] = pd.to_numeric(
        df["Revenue"]
    )

    fig = px.histogram(
        df,
        x="Revenue",
        nbins=60,
        title="Transaction Revenue Distribution"
    )

    fig.write_html(
        OUTPUT_DIR / "revenue_distribution.html"
    )

    print("Revenue distribution chart created!")


# 5. Run Visualization Agent
def run_visualization_agent():

    print("\n========== VISUALIZATION AGENT ==========")

    create_monthly_revenue_chart()

    create_top_products_chart()

    create_country_revenue_chart()

    create_revenue_distribution_chart()

    print("\nAll visualizations saved successfully!")

    print("Output folder:", OUTPUT_DIR)

    print("\nVISUALIZATION AGENT EXECUTED SUCCESSFULLY!")


if __name__ == "__main__":
    run_visualization_agent()
