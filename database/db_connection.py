
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

# Load environment variables
load_dotenv()

# Read database configuration
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

# Validate configuration
required_values = {
    "DB_HOST": DB_HOST,
    "DB_USER": DB_USER,
    "DB_PASSWORD": DB_PASSWORD,
    "DB_NAME": DB_NAME
}

missing_values = [
    key for key, value in required_values.items()
    if not value
]

if missing_values:
    raise ValueError(
        f"Missing database settings in .env: {missing_values}"
    )

# Create MySQL connection URL
database_url = URL.create(
    drivername="mysql+pymysql",
    username=DB_USER,
    password=DB_PASSWORD,
    host=DB_HOST,
    port=int(DB_PORT),
    database=DB_NAME
)

# Create SQLAlchemy engine
engine = create_engine(
    database_url,
    pool_pre_ping=True
)


# Test database connection
def test_connection():
    try:
        with engine.connect() as connection:

            result = connection.execute(
                text("SELECT VERSION(), DATABASE()")
            )

            version, database = result.fetchone()

            print("\nMySQL connection successful!")
            print("MySQL Version:", version)
            print("Connected Database:", database)

    except SQLAlchemyError as error:
        print("Database connection failed!")
        print("Error:", error)


if __name__ == "__main__":
    test_connection()
