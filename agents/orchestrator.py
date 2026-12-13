
from agents.sql_agent import (
    get_sales_kpis,
    get_top_products,
    get_country_revenue,
    get_monthly_revenue
)

from agents.statistics_agent import run_statistics_agent
from agents.visualization_agent import run_visualization_agent
from agents.reporting_agent import generate_report


# 1. Orchestrator: Understand the user's request
def identify_required_agents(question):

    question = question.lower()

    report_keywords = [
        "report", "pdf", "complete analysis",
        "full analysis", "full report"
    ]

    statistics_keywords = [
        "statistics", "statistical", "mean",
        "median", "standard deviation",
        "outlier", "correlation", "variance",
        "skewness"
    ]

    visualization_keywords = [
        "chart", "graph", "visualization",
        "visualize", "plot", "dashboard", "trend"
    ]

    product_keywords = [
        "product", "products", "best-selling",
        "top selling", "top 10"
    ]

    country_keywords = [
        "country", "countries", "market",
        "top-performing country"
    ]

    monthly_keywords = [
        "monthly", "month-wise", "month wise",
        "monthly revenue", "revenue trend"
    ]

    broad_analysis = any(
        word in question
        for word in [
            "analyse sales",
            "analyze sales",
            "sales performance",
            "business performance",
            "overall analysis",
            "complete analysis"
        ]
    )

    return {
        "report": any(word in question for word in report_keywords),
        "statistics": any(word in question for word in statistics_keywords),
        "visualization": any(word in question for word in visualization_keywords),
        "products": broad_analysis or any(
            word in question for word in product_keywords
        ),
        "countries": broad_analysis or any(
            word in question for word in country_keywords
        ),
        "monthly": broad_analysis or any(
            word in question for word in monthly_keywords
        ),
        "kpis": broad_analysis or any(
            word in question
            for word in [
                "total revenue",
                "overall revenue",
                "total sales",
                "total orders",
                "unique customers",
                "total customers",
                "average order value",
                "business kpi"
            ]
        )
    }


# 2. Execute SQL Analyst functions
def run_sql_tasks(tasks):

    if tasks["kpis"]:

        print("\n========== SQL ANALYST: BUSINESS KPIs ==========")

        result = get_sales_kpis()

        for key, value in result.items():
            print(f"{key}: {value}")

    if tasks["products"]:

        print("\n========== SQL ANALYST: TOP PRODUCTS ==========")

        result = get_top_products(10)

        for product in result:
            print(product)

    if tasks["countries"]:

        print("\n========== SQL ANALYST: COUNTRY REVENUE ==========")

        result = get_country_revenue()

        for country in result:
            print(country)

    if tasks["monthly"]:

        print("\n========== SQL ANALYST: MONTHLY REVENUE ==========")

        result = get_monthly_revenue()

        for month in result:
            print(month)


# 3. Main Orchestrator
def run_orchestrator():

    print("\n========================================")
    print("       INSIGHTFLOW AI DATA ANALYST")
    print("========================================")

    question = input("\nAsk your business question: ").strip()

    if not question:
        print("Please enter a business question.")
        return

    print("\nUser Question:", question)

    # Identify required agents
    tasks = identify_required_agents(question)

    print("\n========== ORCHESTRATOR ==========")
    print("Identifying required agents...")

    # Complete report requires statistical reports
    # and visualization files first.
    if tasks["report"]:

        print("\nActivating Statistical Analyst Agent...")
        run_statistics_agent()

        print("\nActivating Visualization Agent...")
        run_visualization_agent()

        print("\nActivating Reporting Agent...")
        generate_report()

        print("\nComplete business report generated!")
        return

    # Run SQL analysis where required
    run_sql_tasks(tasks)

    # Run Statistical Analyst
    if tasks["statistics"]:

        print("\nActivating Statistical Analyst Agent...")
        run_statistics_agent()

    # Run Visualization Agent
    if tasks["visualization"]:

        print("\nActivating Visualization Agent...")
        run_visualization_agent()

    # Check whether a matching task was found
    matched = any(tasks.values())

    if not matched:

        print("\nNo matching analytical task identified.")

        print("\nTry questions such as:")
        print("1. What is the total revenue?")
        print("2. Which country generated the highest revenue?")
        print("3. Show monthly revenue trends.")
        print("4. Identify revenue outliers.")
        print("5. Generate a complete sales report.")

        return

    print("\n========== ANALYSIS COMPLETED ==========")
    print("Orchestrator execution successful!")


if __name__ == "__main__":
    run_orchestrator()
