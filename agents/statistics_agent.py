
import pandas as pd
from pathlib import Path

from sqlalchemy import text
from database.db_connection import engine


# Numeric columns for statistical analysis
NUMERIC_COLUMNS = ["Quantity", "UnitPrice", "Revenue"]


# 1. Load data from MySQL
def load_transaction_data():

    query = """
        SELECT
            Quantity,
            UnitPrice,
            Revenue
        FROM online_retail;
    """

    with engine.connect() as connection:
        df = pd.read_sql_query(text(query), connection)

    # Ensure numeric data types
    for column in NUMERIC_COLUMNS:
        df[column] = pd.to_numeric(
            df[column], errors="coerce"
        )

    df = df.dropna(subset=NUMERIC_COLUMNS)

    print("Dataset loaded successfully!")
    print("Total Records:", len(df))

    return df


# 2. Calculate descriptive statistics
def calculate_descriptive_statistics(df):

    statistics = df[NUMERIC_COLUMNS].describe().T

    statistics["median"] = df[NUMERIC_COLUMNS].median()

    statistics["variance"] = df[NUMERIC_COLUMNS].var()

    statistics["skewness"] = df[NUMERIC_COLUMNS].skew()

    return statistics.round(2)


# 3. Identify outliers using IQR
def detect_outliers(df):

    outlier_results = []

    for column in NUMERIC_COLUMNS:

        q1 = df[column].quantile(0.25)
        q3 = df[column].quantile(0.75)

        iqr = q3 - q1

        lower_limit = q1 - (1.5 * iqr)
        upper_limit = q3 + (1.5 * iqr)

        outliers = df[
            (df[column] < lower_limit)
            | (df[column] > upper_limit)
        ]

        outlier_results.append({
            "Column": column,
            "Q1": round(q1, 2),
            "Q3": round(q3, 2),
            "IQR": round(iqr, 2),
            "Lower_Limit": round(lower_limit, 2),
            "Upper_Limit": round(upper_limit, 2),
            "Outlier_Count": len(outliers),
            "Outlier_Percentage": round(
                len(outliers) / len(df) * 100, 2
            )
        })

    return pd.DataFrame(outlier_results)


# 4. Calculate correlation
def calculate_correlation(df):

    correlation = df[NUMERIC_COLUMNS].corr(
        method="pearson"
    )

    return correlation.round(3)


# 5. Run Statistical Analyst Agent
def run_statistics_agent():

    print("\n========== STATISTICAL ANALYST AGENT ==========")

    # Load dataset
    df = load_transaction_data()

    # Descriptive statistics
    print("\n1. DESCRIPTIVE STATISTICS")

    descriptive_stats = calculate_descriptive_statistics(df)

    print(descriptive_stats)

    # Outlier detection
    print("\n2. OUTLIER ANALYSIS")

    outlier_report = detect_outliers(df)

    print(outlier_report)

    # Correlation
    print("\n3. CORRELATION ANALYSIS")

    correlation = calculate_correlation(df)

    print(correlation)

    # Save reports
    Path("reports").mkdir(exist_ok=True)

    descriptive_stats.to_csv(
        "reports/statistical_summary.csv"
    )

    outlier_report.to_csv(
        "reports/outlier_report.csv",
        index=False
    )

    correlation.to_csv(
        "reports/correlation_matrix.csv"
    )

    print("\nStatistical reports saved successfully!")

    print("\nSTATISTICAL ANALYST AGENT EXECUTED SUCCESSFULLY!")


if __name__ == "__main__":
    run_statistics_agent()
