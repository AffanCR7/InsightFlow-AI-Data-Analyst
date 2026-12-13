
import pandas as pd
import os

# Load dataset
df = pd.read_excel("data/raw/Online Retail.xlsx")


# 1. BASIC DATA INSPECTION

print("\n========== FIRST FIVE RECORDS ==========")
print(df.head())

print("\n========== DATASET SHAPE ==========")
print(df.shape)

print("\n========== COLUMN NAMES ==========")
print(df.columns.tolist())

print("\n========== DATA TYPES ==========")
print(df.dtypes)

print("\n========== DATASET INFORMATION ==========")
df.info()


# 2. MISSING VALUE ANALYSIS

print("\n========== MISSING VALUE ANALYSIS ==========")

missing_values = df.isnull().sum()

missing_percentage = (missing_values / len(df)) * 100

missing_report = pd.DataFrame({
    "Missing_Count": missing_values,
    "Missing_Percentage": missing_percentage.round(2)
})

print(missing_report[missing_report["Missing_Count"] > 0])


# 3. DUPLICATE RECORD ANALYSIS

print("\n========== DUPLICATE RECORD ANALYSIS ==========")

duplicate_count = df.duplicated().sum()

print("Total Duplicate Rows:", duplicate_count)


# 4. COLUMN-WISE DATA QUALITY REPORT

print("\n========== DATA QUALITY REPORT ==========")

quality_report = pd.DataFrame({
    "Data_Type": df.dtypes.astype(str),
    "Non_Null_Count": df.notnull().sum(),
    "Missing_Count": df.isnull().sum(),
    "Missing_Percentage": (
        df.isnull().sum() / len(df) * 100
    ).round(2),
    "Unique_Values": df.nunique()
})

print(quality_report)


# 5. SAVE DATA QUALITY REPORT

os.makedirs("reports", exist_ok=True)

quality_report.to_csv(
    "reports/data_quality_report.csv"
)

print("\nData quality report saved successfully!")
