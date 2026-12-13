
from sqlalchemy import text
from database.db_connection import engine


# 1. Execute SQL and return one result
def fetch_one(query):
    with engine.connect() as connection:
        result = connection.execute(text(query))
        return dict(result.mappings().one())


# 2. Execute SQL and return multiple results
def fetch_all(query, params=None):
    with engine.connect() as connection:
        result = connection.execute(text(query), params or {})
        return [dict(row) for row in result.mappings().all()]


# 3. Calculate business KPIs
def get_sales_kpis():

    query = """
        SELECT
            ROUND(SUM(Revenue), 2) AS Total_Revenue,
            COUNT(DISTINCT InvoiceNo) AS Total_Orders,
            COUNT(DISTINCT CustomerID) AS Total_Customers,
            SUM(Quantity) AS Total_Units_Sold,
            ROUND(
                SUM(Revenue) /
                NULLIF(COUNT(DISTINCT InvoiceNo), 0),
                2
            ) AS Average_Order_Value
        FROM online_retail;
    """

    return fetch_one(query)



# 4. Find top-performing products
def get_top_products(limit=10):

    if not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("Limit must be an integer between 1 and 100.")

    query = """
        SELECT
            MIN(StockCode) AS StockCode,
            MIN(Description) AS Description,
            ROUND(SUM(Revenue), 2) AS Total_Revenue
        FROM online_retail
        GROUP BY
            HEX(StockCode),
            HEX(Description)
        ORDER BY Total_Revenue DESC
        LIMIT :limit_value;
    """

    return fetch_all(query, {"limit_value": limit})



# 5. Calculate country-wise revenue
def get_country_revenue():

    query = """
        SELECT
            Country,
            ROUND(SUM(Revenue), 2) AS Total_Revenue
        FROM online_retail
        GROUP BY Country
        ORDER BY Total_Revenue DESC
        LIMIT 10;
    """

    return fetch_all(query)


# 6. Calculate monthly revenue
def get_monthly_revenue():

    query = """
        SELECT
            DATE_FORMAT(InvoiceDate, '%Y-%m') AS Month,
            ROUND(SUM(Revenue), 2) AS Monthly_Revenue
        FROM online_retail
        GROUP BY DATE_FORMAT(InvoiceDate, '%Y-%m')
        ORDER BY Month;
    """

    return fetch_all(query)


# 7. Test all SQL Analyst Agent functions
def run_sql_agent():

    print("\n========== SQL ANALYST AGENT ==========")

    print("\n1. BUSINESS KPIs")

    kpis = get_sales_kpis()

    for metric, value in kpis.items():
        print(f"{metric}: {value}")

    print("\n2. TOP 10 PRODUCTS")

    products = get_top_products()

    for product in products:
        print(product)

    print("\n3. COUNTRY-WISE REVENUE")

    countries = get_country_revenue()

    for country in countries:
        print(country)

    print("\n4. MONTHLY REVENUE")

    monthly = get_monthly_revenue()

    for month in monthly:
        print(month)

    print("\nSQL ANALYST AGENT EXECUTED SUCCESSFULLY!")


if __name__ == "__main__":
    run_sql_agent()
