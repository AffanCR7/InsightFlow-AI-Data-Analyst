
import pandas as pd

from sqlalchemy import text
from sqlalchemy.types import (
    String,
    Text,
    Integer,
    BigInteger,
    DateTime,
    Numeric,
    Boolean
)

from database.db_connection import engine


# 1. Load processed sales dataset
print("Loading processed dataset...")

df = pd.read_csv(
    "data/processed/online_retail_sales.csv",
    dtype={
        "InvoiceNo": "string",
        "StockCode": "string"
    },
    parse_dates=["InvoiceDate"],
    low_memory=False
)

df["CustomerID"] = pd.to_numeric(
    df["CustomerID"], errors="coerce"
).astype("Int64")

print("Dataset loaded successfully!")
print("Total records:", len(df))


# 2. Define MySQL column data types
sql_types = {
    "InvoiceNo": String(20),
    "StockCode": String(20),
    "Description": Text(),
    "Quantity": Integer(),
    "InvoiceDate": DateTime(),
    "UnitPrice": Numeric(10, 2),
    "CustomerID": BigInteger(),
    "Country": String(100),
    "Is_Cancelled_Invoice": Boolean(),
    "Is_Return": Boolean(),
    "Revenue": Numeric(12, 2)
}


# 3. Load data into MySQL
print("\nUploading records to MySQL...")

df.to_sql(
    name="online_retail",
    con=engine,
    if_exists="replace",
    index=False,
    chunksize=5000,
    dtype=sql_types
)

print("Dataset uploaded successfully!")


# 4. Verify uploaded records
with engine.connect() as connection:

    result = connection.execute(
        text("SELECT COUNT(*) FROM online_retail")
    )

    total_records = result.scalar_one()

    print("\n========== MYSQL VERIFICATION ==========")
    print("Database: insightflow_db")
    print("Table: online_retail")
    print("Uploaded Records:", total_records)


print("\nMySQL data loading completed!")
