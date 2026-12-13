
import pandas as pd
from pathlib import Path

# 1. Load original dataset
df = pd.read_excel("data/raw/Online Retail.xlsx")

print("Original Records:", len(df))


# 2. Remove exact duplicate rows
duplicate_count = df.duplicated().sum()

df = df.drop_duplicates().copy()

print("Duplicates Removed:", duplicate_count)
print("Records After Removing Duplicates:", len(df))


# 3. Handle data types
df["InvoiceNo"] = df["InvoiceNo"].astype("string").str.strip()

df["CustomerID"] = pd.to_numeric(
    df["CustomerID"], errors="coerce"
).astype("Int64")

df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"], errors="coerce"
)

df["Quantity"] = pd.to_numeric(
    df["Quantity"], errors="coerce"
)

df["UnitPrice"] = pd.to_numeric(
    df["UnitPrice"], errors="coerce"
)


# 4. Identify cancelled invoices
df["Is_Cancelled_Invoice"] = (
    df["InvoiceNo"].str.upper().str.startswith("C", na=False)
)


# 5. Identify returned products
df["Is_Return"] = df["Quantity"] < 0


# 6. Calculate revenue
df["Revenue"] = df["Quantity"] * df["UnitPrice"]


# 7. Create sales-only dataset
# Keep cancelled invoices and returns in the main dataset.
# Exclude them from the sales-only dataset.

sales_df = df[
    (~df["Is_Cancelled_Invoice"])
    & (df["Quantity"] > 0)
    & (df["UnitPrice"] >= 0)
].copy()


# 8. Save processed datasets
Path("data/processed").mkdir(parents=True, exist_ok=True)

df.to_csv(
    "data/processed/online_retail_cleaned.csv",
    index=False
)

sales_df.to_csv(
    "data/processed/online_retail_sales.csv",
    index=False
)


# 9. Display cleaning summary
print("\n========== CLEANING SUMMARY ==========")

print("Original Records:", len(pd.read_excel("data/raw/Online Retail.xlsx")))
print("Duplicate Rows Removed:", duplicate_count)
print("Cleaned Records:", len(df))
print("Cancelled Invoices:", df["Is_Cancelled_Invoice"].sum())
print("Returned Transactions:", df["Is_Return"].sum())
print("Sales Records:", len(sales_df))

print("\nRemaining Missing Values:")
print(df.isnull().sum())

print("\nCleaned datasets saved successfully!")
