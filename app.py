from __future__ import annotations

import hashlib
import io
from datetime import datetime
from pathlib import Path
from typing import Any, TypedDict

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from langgraph.graph import END, START, StateGraph


# ============================================================================
# 1. STREAMLIT PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="InsightFlow | Multi-Agent Data Analyst",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

REPORT_DIR = Path("reports")
CHART_DIR = REPORT_DIR / "visualizations"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
CHART_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================================
# 2. SESSION STATE: ONE ACTIVE DATASET FOR THE WHOLE APPLICATION
# ============================================================================

DEFAULT_SESSION_STATE = {
    "active_data_source": "mysql",
    "active_dataset_name": "Online Retail",
    "active_dataset_df": None,
    "active_dataset_token": "mysql:online_retail",
    "column_mapping": None,
    "column_mapping_token": None,
    "last_processed_upload_token": None,
    "last_report_bytes": None,
    "last_report_dataset_token": None,
    "last_assistant_result": None,
}

for state_key, default_value in DEFAULT_SESSION_STATE.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_value
# Detect whether the application is running in cloud mode
def is_cloud_deployment():

    try:
        return (
            str(st.secrets.get("APP_MODE", "local")).lower()
            == "cloud"
        )
    except Exception:
        return False


IS_CLOUD_DEPLOYMENT = is_cloud_deployment()

INITIAL_DATA_SOURCE = (
    "upload" if IS_CLOUD_DEPLOYMENT else "mysql"
)

INITIAL_DATASET_NAME = (
    "No dataset uploaded"
    if IS_CLOUD_DEPLOYMENT
    else "Online Retail"
)

# ============================================================================
# 3. MYSQL ACCESS (LAZY IMPORT SO THE APP CAN ALSO RUN WITHOUT MYSQL)
# ============================================================================

@st.cache_data(ttl=300, show_spinner=False)
def load_mysql_dataset() -> pd.DataFrame:
    """Load the local MySQL Online Retail table when MySQL is selected."""
    try:
        from sqlalchemy import text
        from database.db_connection import engine

        with engine.connect() as connection:
            dataframe = pd.read_sql_query(
                text("SELECT * FROM online_retail"),
                connection,
            )

        if dataframe.empty:
            raise ValueError("The MySQL table online_retail is empty.")

        return dataframe

    except Exception as exc:
        raise RuntimeError(
            "Could not load the MySQL dataset. Check that MySQL80 is running, "
            "the insightflow_db database exists, and your local .env settings "
            f"are correct. Original error: {exc}"
        ) from exc


def get_active_dataset() -> pd.DataFrame:
    """Return the dataset currently selected by the user."""
    if st.session_state["active_data_source"] == "upload":
        dataframe = st.session_state.get("active_dataset_df")
        if dataframe is None:
            raise ValueError(
                "No uploaded dataset is active. Upload a CSV or Excel file "
                "from the Data Explorer page."
            )
        return dataframe.copy()

    return load_mysql_dataset().copy()


def switch_to_mysql() -> None:
    """Switch the active source back to the original MySQL table."""
    st.session_state["active_data_source"] = "mysql"
    st.session_state["active_dataset_name"] = "Online Retail"
    st.session_state["active_dataset_df"] = None
    st.session_state["active_dataset_token"] = "mysql:online_retail"
    st.session_state["column_mapping"] = None
    st.session_state["column_mapping_token"] = None
    st.session_state["last_report_bytes"] = None
    st.session_state["last_report_dataset_token"] = None
    st.session_state["last_assistant_result"] = None
    st.cache_data.clear()


# ============================================================================
# 4. UPLOAD AND COLUMN DETECTION
# ============================================================================

COLUMN_ALIASES = {
    "revenue": [
        "revenue", "sales", "salesamount", "totalamount", "amount",
        "purchaseamount", "purchaseamountusd", "amountusd", "lineamount",
        "totalrevenue", "net_sales", "grosssales", "orderamount",
    ],
    "quantity": [
        "quantity", "qty", "units", "unitssold", "quantitysold",
        "itemquantity", "orderquantity",
    ],
    "unit_price": [
        "unitprice", "unit_price", "priceperunit", "sellingprice",
        "itemprice", "price",
    ],
    "date": [
        "invoicedate", "date", "orderdate", "purchase_date", "purchasedate",
        "transactiondate", "createdat", "timestamp", "salesdate",
    ],
    "order_id": [
        "invoiceno", "invoice", "orderid", "order_id", "transactionid",
        "transaction_id", "purchaseid", "bookingid",
    ],
    "customer_id": [
        "customerid", "customer_id", "customer", "clientid", "userid",
        "buyerid",
    ],
    "product": [
        "description", "productname", "product_name", "product", "item",
        "itemname", "stockcode", "sku", "category", "productcategory",
    ],
    "country": [
        "country", "countries", "region", "market", "customer_country",
    ],
}

COLUMN_LABELS = {
    "revenue": "Revenue / Sales Amount",
    "quantity": "Quantity / Units",
    "unit_price": "Unit Price",
    "date": "Date / Transaction Date",
    "order_id": "Order / Invoice ID",
    "customer_id": "Customer ID",
    "product": "Product / Category",
    "country": "Country / Region",
}


def normalize_column_name(column_name: Any) -> str:
    """Normalize a column name for matching common business field names."""
    return "".join(ch.lower() for ch in str(column_name) if ch.isalnum())


def detect_column_mapping(dataframe: pd.DataFrame) -> dict[str, str | None]:
    """Automatically detect common analytical columns in a new dataset."""
    normalized_to_original: dict[str, str] = {}

    for column in dataframe.columns:
        normalized_to_original.setdefault(
            normalize_column_name(column), str(column)
        )

    detected: dict[str, str | None] = {}
    for field, aliases in COLUMN_ALIASES.items():
        detected[field] = None
        for alias in aliases:
            normalized_alias = normalize_column_name(alias)
            if normalized_alias in normalized_to_original:
                detected[field] = normalized_to_original[normalized_alias]
                break

    # Prefer the actual revenue column. If none exists, a revenue measure
    # can be calculated later from quantity multiplied by unit price.
    return detected


def read_uploaded_dataset(uploaded_file) -> pd.DataFrame:
    """Read CSV or Excel uploads without changing the MySQL table."""
    file_bytes = uploaded_file.getvalue()
    filename = uploaded_file.name.lower()

    if filename.endswith(".csv"):
        try:
            dataframe = pd.read_csv(
                io.BytesIO(file_bytes),
                low_memory=False,
                encoding_errors="replace",
            )
        except TypeError:
            # Compatibility fallback for older pandas versions.
            dataframe = pd.read_csv(
                io.BytesIO(file_bytes),
                low_memory=False,
            )
    elif filename.endswith(".xlsx"):
        dataframe = pd.read_excel(io.BytesIO(file_bytes))
    else:
        raise ValueError("Please upload a CSV or XLSX file.")

    if dataframe.empty:
        raise ValueError("The uploaded dataset contains no rows.")

    # Remove accidental whitespace from column labels, preserving the data.
    dataframe.columns = [str(column).strip() for column in dataframe.columns]
    return dataframe


def activate_uploaded_dataset(uploaded_file) -> pd.DataFrame:
    """Store the uploaded DataFrame in Streamlit session state."""
    file_bytes = uploaded_file.getvalue()
    file_hash = hashlib.sha256(file_bytes).hexdigest()[:16]
    upload_token = f"upload:{uploaded_file.name}:{file_hash}"

    if upload_token != st.session_state.get("last_processed_upload_token"):
        dataframe = read_uploaded_dataset(uploaded_file)
        mapping = detect_column_mapping(dataframe)

        st.session_state["active_dataset_df"] = dataframe
        st.session_state["active_data_source"] = "upload"
        st.session_state["active_dataset_name"] = uploaded_file.name
        st.session_state["active_dataset_token"] = upload_token
        st.session_state["column_mapping"] = mapping
        st.session_state["column_mapping_token"] = upload_token
        st.session_state["last_processed_upload_token"] = upload_token
        st.session_state["last_report_bytes"] = None
        st.session_state["last_report_dataset_token"] = None
        st.session_state["last_assistant_result"] = None
        st.cache_data.clear()

    dataframe = st.session_state.get("active_dataset_df")
    if dataframe is None:
        raise ValueError("The uploaded dataset could not be activated.")
    return dataframe.copy()


def get_column_mapping(dataframe: pd.DataFrame) -> dict[str, str | None]:
    """Return the mapping for the active dataset, detecting it if needed."""
    dataset_token = st.session_state.get("active_dataset_token")
    mapping = st.session_state.get("column_mapping")

    if (
        mapping is None
        or st.session_state.get("column_mapping_token") != dataset_token
    ):
        mapping = detect_column_mapping(dataframe)
        st.session_state["column_mapping"] = mapping
        st.session_state["column_mapping_token"] = dataset_token

    # Ignore mapped fields that no longer exist in the current DataFrame.
    return {
        field: value if value in dataframe.columns else None
        for field, value in mapping.items()
    }


# ============================================================================
# 5. PREPARE DATA FOR GENERIC ANALYSIS
# ============================================================================


def prepare_analytics_dataframe(
    dataframe: pd.DataFrame,
    mapping: dict[str, str | None],
) -> pd.DataFrame:
    """Create consistent internal fields without altering source columns."""
    work = dataframe.copy()

    revenue_column = mapping.get("revenue")
    quantity_column = mapping.get("quantity")
    unit_price_column = mapping.get("unit_price")
    date_column = mapping.get("date")
    order_column = mapping.get("order_id")
    customer_column = mapping.get("customer_id")
    product_column = mapping.get("product")
    country_column = mapping.get("country")

    if revenue_column:
        work["_if_revenue"] = pd.to_numeric(
            work[revenue_column], errors="coerce"
        )
    elif quantity_column and unit_price_column:
        quantity_values = pd.to_numeric(
            work[quantity_column], errors="coerce"
        )
        unit_price_values = pd.to_numeric(
            work[unit_price_column], errors="coerce"
        )
        work["_if_revenue"] = quantity_values * unit_price_values
    else:
        work["_if_revenue"] = np.nan

    if quantity_column:
        work["_if_quantity"] = pd.to_numeric(
            work[quantity_column], errors="coerce"
        )
    else:
        work["_if_quantity"] = np.nan

    if unit_price_column:
        work["_if_unit_price"] = pd.to_numeric(
            work[unit_price_column], errors="coerce"
        )
    else:
        work["_if_unit_price"] = np.nan

    if date_column:
        work["_if_date"] = pd.to_datetime(
            work[date_column], errors="coerce"
        )
    else:
        work["_if_date"] = pd.NaT

    work["_if_order_id"] = (
        work[order_column] if order_column else pd.Series(
            np.arange(len(work)), index=work.index
        )
    )
    work["_if_customer_id"] = (
        work[customer_column] if customer_column else np.nan
    )
    work["_if_product"] = (
        work[product_column].astype("string") if product_column else pd.NA
    )
    work["_if_country"] = (
        work[country_column].astype("string") if country_column else pd.NA
    )

    return work


def dataset_kpis(work: pd.DataFrame) -> dict[str, Any]:
    revenue = work["_if_revenue"].dropna()
    quantity = work["_if_quantity"].dropna()

    total_orders = int(work["_if_order_id"].nunique(dropna=True))
    total_customers = (
        int(work["_if_customer_id"].nunique(dropna=True))
        if work["_if_customer_id"].notna().any()
        else None
    )
    total_revenue = float(revenue.sum()) if not revenue.empty else None
    total_units = float(quantity.sum()) if not quantity.empty else None
    average_order_value = (
        total_revenue / total_orders
        if total_revenue is not None and total_orders > 0
        else None
    )

    return {
        "total_rows": int(len(work)),
        "total_revenue": total_revenue,
        "total_orders": total_orders,
        "total_customers": total_customers,
        "total_units": total_units,
        "average_order_value": average_order_value,
    }


def grouped_revenue(
    work: pd.DataFrame,
    grouping_column: str,
    output_column: str,
    limit: int = 10,
) -> pd.DataFrame:
    available = work.dropna(subset=[grouping_column, "_if_revenue"])
    if available.empty:
        return pd.DataFrame(columns=[output_column, "Revenue"])

    result = (
        available.groupby(grouping_column, dropna=False)["_if_revenue"]
        .sum()
        .sort_values(ascending=False)
        .head(limit)
        .reset_index()
    )
    result.columns = [output_column, "Revenue"]
    return result


def monthly_revenue_data(work: pd.DataFrame) -> pd.DataFrame:
    available = work.dropna(subset=["_if_date", "_if_revenue"]).copy()
    if available.empty:
        return pd.DataFrame(columns=["Month", "Revenue"])

    available["Month"] = available["_if_date"].dt.to_period("M").astype(str)
    result = (
        available.groupby("Month", as_index=False)["_if_revenue"]
        .sum()
        .sort_values("Month")
    )
    return result.rename(columns={"_if_revenue": "Revenue"})


def dataset_statistics(
    dataframe: pd.DataFrame,
    work: pd.DataFrame,
    mapping: dict[str, str | None],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Calculate descriptive statistics, IQR outliers and correlation."""
    candidate_columns: list[str] = []

    for field in ("revenue", "quantity", "unit_price"):
        source_column = mapping.get(field)
        if source_column and source_column in dataframe.columns:
            candidate_columns.append(source_column)

    excluded_names = {"_if_revenue", "_if_quantity", "_if_unit_price"}
    for column in dataframe.select_dtypes(include=[np.number]).columns:
        normalized = normalize_column_name(column)
        if any(token in normalized for token in ("id", "code", "phone", "zip", "postal")):
            continue
        if column not in excluded_names:
            candidate_columns.append(str(column))

    numeric_data = pd.DataFrame(index=dataframe.index)
    for column in dict.fromkeys(candidate_columns):
        numeric_data[column] = pd.to_numeric(
            dataframe[column], errors="coerce"
        )

    # Add derived revenue or quantity if the source fields allow it.
    if "_if_revenue" not in numeric_data.columns and work["_if_revenue"].notna().any():
        numeric_data["Revenue (calculated)" if not mapping.get("revenue") else "Revenue"] = work["_if_revenue"]
    if "_if_quantity" not in numeric_data.columns and work["_if_quantity"].notna().any():
        numeric_data["Quantity (calculated)" ] = work["_if_quantity"]

    numeric_data = numeric_data.dropna(axis=1, how="all")
    numeric_data = numeric_data.loc[:, ~numeric_data.columns.duplicated()]

    if numeric_data.empty:
        empty = pd.DataFrame()
        return empty, empty, empty

    descriptive = numeric_data.describe().T
    descriptive["median"] = numeric_data.median()
    descriptive["variance"] = numeric_data.var()
    descriptive["skewness"] = numeric_data.skew()
    descriptive = descriptive.round(3)

    outlier_rows = []
    for column in numeric_data.columns:
        values = numeric_data[column].dropna()
        if values.empty:
            continue
        q1 = values.quantile(0.25)
        q3 = values.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        count = int(((values < lower) | (values > upper)).sum())

        outlier_rows.append({
            "Column": column,
            "Q1": q1,
            "Q3": q3,
            "IQR": iqr,
            "Lower_Limit": lower,
            "Upper_Limit": upper,
            "Outlier_Count": count,
            "Outlier_Percentage": (count / len(values)) * 100,
        })

    outliers = pd.DataFrame(outlier_rows).round(3)
    correlation = numeric_data.corr(method="pearson").round(3)
    return descriptive, outliers, correlation


def build_analysis_results(
    dataframe: pd.DataFrame,
    mapping: dict[str, str | None],
    tasks: dict[str, bool] | None = None,
) -> dict[str, Any]:
    """Calculate only results supported by the active dataset."""
    tasks = tasks or {
        "kpis": True,
        "products": True,
        "countries": True,
        "monthly": True,
        "statistics": True,
        "visualization": True,
        "report": False,
    }

    work = prepare_analytics_dataframe(dataframe, mapping)
    results: dict[str, Any] = {}

    if tasks.get("kpis") or tasks.get("report"):
        results["kpis"] = dataset_kpis(work)

    if (tasks.get("products") or tasks.get("report")) and mapping.get("product"):
        results["products"] = grouped_revenue(
            work, "_if_product", "Product", limit=10
        )

    if (tasks.get("countries") or tasks.get("report")) and mapping.get("country"):
        results["countries"] = grouped_revenue(
            work, "_if_country", "Country", limit=10
        )

    if (tasks.get("monthly") or tasks.get("report")) and mapping.get("date"):
        results["monthly"] = monthly_revenue_data(work)

    if tasks.get("statistics") or tasks.get("report"):
        stats, outliers, correlation = dataset_statistics(
            dataframe, work, mapping
        )
        results["statistics"] = stats
        results["outliers"] = outliers
        results["correlation"] = correlation

    return results


# ============================================================================
# 6. GENERIC CHART CREATION
# ============================================================================


def create_dataset_charts(
    dataframe: pd.DataFrame,
    mapping: dict[str, str | None],
) -> dict[str, Any]:
    work = prepare_analytics_dataframe(dataframe, mapping)
    charts: dict[str, Any] = {}

    monthly = monthly_revenue_data(work)
    if not monthly.empty:
        charts["monthly"] = px.line(
            monthly,
            x="Month",
            y="Revenue",
            markers=True,
            title="Monthly Revenue Trend",
        )

    countries = grouped_revenue(work, "_if_country", "Country", limit=10)
    if not countries.empty:
        charts["countries"] = px.bar(
            countries.sort_values("Revenue"),
            x="Revenue",
            y="Country",
            orientation="h",
            title="Top Countries / Regions by Revenue",
        )

    products = grouped_revenue(work, "_if_product", "Product", limit=10)
    if not products.empty:
        charts["products"] = px.bar(
            products.sort_values("Revenue"),
            x="Revenue",
            y="Product",
            orientation="h",
            title="Top Products / Categories by Revenue",
        )

    revenue_values = work["_if_revenue"].dropna()
    if not revenue_values.empty:
        charts["distribution"] = px.histogram(
            x=revenue_values,
            nbins=50,
            labels={"x": "Revenue / Amount"},
            title="Revenue / Amount Distribution",
        )

    return charts


# ============================================================================
# 7. PDF REPORT GENERATION FOR THE ACTIVE DATASET
# ============================================================================


def build_pdf_report(
    dataframe: pd.DataFrame,
    mapping: dict[str, str | None],
) -> bytes:
    """Create a PDF report in memory for whichever dataset is active."""
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )

    work = prepare_analytics_dataframe(dataframe, mapping)
    results = build_analysis_results(dataframe, mapping)
    kpis = results.get("kpis", dataset_kpis(work))

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=38,
        bottomMargin=38,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "InsightFlowTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#164E63"),
        fontSize=18,
        leading=22,
    )

    story = [
        Paragraph("INSIGHTFLOW – DATA ANALYSIS REPORT", title_style),
        Spacer(1, 8),
        Paragraph(
            f"Dataset: {st.session_state.get('active_dataset_name', 'Active dataset')}",
            styles["Normal"],
        ),
        Paragraph(
            f"Generated: {datetime.now().strftime('%d %b %Y, %H:%M')}",
            styles["Normal"],
        ),
        Spacer(1, 16),
    ]

    def add_table(title: str, rows: list[list[Any]], widths=None) -> None:
        story.append(Paragraph(title, styles["Heading2"]))
        table = Table(rows, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#164E63")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(table)
        story.append(Spacer(1, 14))

    def fmt(value: Any) -> str:
        if value is None or pd.isna(value):
            return "N/A"
        if isinstance(value, (int, np.integer)):
            return f"{int(value):,}"
        if isinstance(value, (float, np.floating)):
            return f"{float(value):,.2f}"
        return str(value)

    kpi_rows = [["Metric", "Value"], ["Rows", fmt(kpis["total_rows"])]]
    if kpis.get("total_revenue") is not None:
        kpi_rows.append(["Total revenue / amount", fmt(kpis["total_revenue"])])
    kpi_rows.append(["Distinct orders / transactions", fmt(kpis["total_orders"])])
    if kpis.get("total_customers") is not None:
        kpi_rows.append(["Distinct customers", fmt(kpis["total_customers"])])
    if kpis.get("total_units") is not None:
        kpi_rows.append(["Total units / quantity", fmt(kpis["total_units"])])
    if kpis.get("average_order_value") is not None:
        kpi_rows.append(["Average amount per order", fmt(kpis["average_order_value"])])
    add_table("1. Dataset and KPI Summary", kpi_rows, [260, 220])

    if "products" in results and not results["products"].empty:
        rows = [["Product / Category", "Revenue / Amount"]]
        for _, row in results["products"].iterrows():
            rows.append([str(row["Product"]), fmt(row["Revenue"])])
        add_table("2. Top Products / Categories", rows, [300, 180])

    if "countries" in results and not results["countries"].empty:
        rows = [["Country / Region", "Revenue / Amount"]]
        for _, row in results["countries"].iterrows():
            rows.append([str(row["Country"]), fmt(row["Revenue"])])
        add_table("3. Country / Region Performance", rows, [300, 180])

    if "monthly" in results and not results["monthly"].empty:
        rows = [["Month", "Revenue / Amount"]]
        for _, row in results["monthly"].iterrows():
            rows.append([str(row["Month"]), fmt(row["Revenue"])])
        add_table("4. Monthly Trend", rows, [240, 240])

    stats = results.get("statistics", pd.DataFrame())
    if not stats.empty:
        rows = [["Variable", "Mean", "Median", "Std. Dev."]]
        for variable, row in stats.iterrows():
            rows.append([
                str(variable), fmt(row.get("mean")),
                fmt(row.get("median")), fmt(row.get("std")),
            ])
        add_table("5. Descriptive Statistics", rows, [170, 100, 100, 110])

    outliers = results.get("outliers", pd.DataFrame())
    if not outliers.empty:
        rows = [["Variable", "Outlier Count", "Outlier %"]]
        for _, row in outliers.iterrows():
            rows.append([
                str(row["Column"]),
                fmt(row["Outlier_Count"]),
                f"{float(row['Outlier_Percentage']):.2f}%",
            ])
        add_table("6. IQR Outlier Analysis", rows, [200, 140, 140])

    story.append(Paragraph("7. Data Quality Notes", styles["Heading2"]))
    story.append(Paragraph(
        f"The dataset contains {len(dataframe):,} rows and "
        f"{len(dataframe.columns):,} columns. Exact duplicate rows: "
        f"{int(dataframe.duplicated().sum()):,}. Missing cells: "
        f"{int(dataframe.isna().sum().sum()):,}. Outliers are flagged for "
        "review and are not automatically removed.",
        styles["BodyText"],
    ))

    document.build(story)
    return buffer.getvalue()


# ============================================================================
# 8. DATASET-AWARE LANGGRAPH WORKFLOW FOR THE STREAMLIT ASSISTANT
# ============================================================================

class ActiveAnalystState(TypedDict, total=False):
    question: str
    dataframe: pd.DataFrame
    mapping: dict[str, str | None]
    tasks: dict[str, bool]
    kpis: dict[str, Any]
    products: pd.DataFrame
    countries: pd.DataFrame
    monthly: pd.DataFrame
    statistics: pd.DataFrame
    outliers: pd.DataFrame
    correlation: pd.DataFrame
    report_bytes: bytes
    status: str


def classify_active_question(question: str) -> dict[str, bool]:
    text_value = question.lower()

    report = any(word in text_value for word in [
        "report", "pdf", "complete analysis", "full analysis", "full report"
    ])
    statistics = any(word in text_value for word in [
        "statistic", "mean", "median", "standard deviation", "std dev",
        "outlier", "correlation", "variance", "skewness", "distribution"
    ])
    visualization = any(word in text_value for word in [
        "chart", "graph", "visual", "plot", "dashboard", "trend"
    ])
    products = any(word in text_value for word in [
        "product", "products", "item", "category", "best-selling", "top selling"
    ])
    countries = any(word in text_value for word in [
        "country", "countries", "region", "market"
    ])
    monthly = any(word in text_value for word in [
        "monthly", "month-wise", "month wise", "by month", "month"
    ])
    broad = any(word in text_value for word in [
        "analyse sales", "analyze sales", "sales performance",
        "business performance", "overall analysis", "complete analysis"
    ])
    kpis = broad or any(word in text_value for word in [
        "revenue", "sales", "orders", "customers", "average order value",
        "kpi", "performance"
    ])

    if report or broad:
        kpis = products = countries = monthly = statistics = visualization = True

    return {
        "report": report,
        "statistics": statistics,
        "visualization": visualization,
        "products": products,
        "countries": countries,
        "monthly": monthly,
        "kpis": kpis,
    }


def classify_active_node(state: ActiveAnalystState) -> dict[str, Any]:
    tasks = classify_active_question(state.get("question", ""))
    return {"tasks": tasks, "status": "Question classified."}


def active_sql_node(state: ActiveAnalystState) -> dict[str, Any]:
    dataframe = state["dataframe"]
    mapping = state["mapping"]
    results = build_analysis_results(dataframe, mapping, state["tasks"])
    updates: dict[str, Any] = {"status": "Dataset analysis completed."}

    for key in ("kpis", "products", "countries", "monthly"):
        if key in results:
            updates[key] = results[key]
    return updates


def active_statistics_node(state: ActiveAnalystState) -> dict[str, Any]:
    dataframe = state["dataframe"]
    mapping = state["mapping"]
    work = prepare_analytics_dataframe(dataframe, mapping)
    stats, outliers, correlation = dataset_statistics(dataframe, work, mapping)
    return {
        "statistics": stats,
        "outliers": outliers,
        "correlation": correlation,
        "status": "Statistical analysis completed.",
    }


def active_visualization_node(state: ActiveAnalystState) -> dict[str, Any]:
    return {"status": "Visualization results are ready."}


def active_reporting_node(state: ActiveAnalystState) -> dict[str, Any]:
    report_bytes = build_pdf_report(
        state["dataframe"],
        state["mapping"],
    )
    return {
        "report_bytes": report_bytes,
        "status": "Report generated for the active dataset.",
    }


def route_after_active_classification(state: ActiveAnalystState):
    tasks = state.get("tasks", {})
    if not any(tasks.values()):
        return END
    if tasks.get("kpis") or tasks.get("products") or tasks.get("countries") or tasks.get("monthly") or tasks.get("report"):
        return "sql_analyst"
    if tasks.get("statistics"):
        return "statistics"
    if tasks.get("visualization"):
        return "visualization"
    return END


def route_after_active_sql(state: ActiveAnalystState):
    tasks = state.get("tasks", {})
    if tasks.get("statistics") or tasks.get("report"):
        return "statistics"
    if tasks.get("visualization"):
        return "visualization"
    return END


def route_after_active_statistics(state: ActiveAnalystState):
    tasks = state.get("tasks", {})
    if tasks.get("visualization") or tasks.get("report"):
        return "visualization"
    return END


def route_after_active_visualization(state: ActiveAnalystState):
    if state.get("tasks", {}).get("report"):
        return "reporting"
    return END


def build_active_workflow():
    graph = StateGraph(ActiveAnalystState)
    graph.add_node("classify", classify_active_node)
    graph.add_node("sql_analyst", active_sql_node)
    graph.add_node("statistics", active_statistics_node)
    graph.add_node("visualization", active_visualization_node)
    graph.add_node("reporting", active_reporting_node)

    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", route_after_active_classification)
    graph.add_conditional_edges("sql_analyst", route_after_active_sql)
    graph.add_conditional_edges("statistics", route_after_active_statistics)
    graph.add_conditional_edges("visualization", route_after_active_visualization)
    graph.add_edge("reporting", END)
    return graph.compile()


ACTIVE_DATASET_WORKFLOW = build_active_workflow()


# ============================================================================
# 9. SHARED UI HELPERS
# ============================================================================


def get_dataset_context():
    dataframe = get_active_dataset()
    mapping = get_column_mapping(dataframe)
    work = prepare_analytics_dataframe(dataframe, mapping)
    return dataframe, mapping, work


def show_kpi_metrics(work: pd.DataFrame) -> None:
    kpis = dataset_kpis(work)
    columns = st.columns(4)

    columns[0].metric(
        "Rows",
        f"{kpis['total_rows']:,}",
    )
    columns[1].metric(
        "Revenue / Amount",
        f"{kpis['total_revenue']:,.2f}" if kpis["total_revenue"] is not None else "Not mapped",
    )
    columns[2].metric(
        "Orders / Transactions",
        f"{kpis['total_orders']:,}",
    )
    columns[3].metric(
        "Customers",
        f"{kpis['total_customers']:,}" if kpis["total_customers"] is not None else "Not mapped",
    )


def show_dataset_charts(dataframe: pd.DataFrame, mapping: dict[str, str | None]) -> None:
    charts = create_dataset_charts(dataframe, mapping)
    if not charts:
        st.info(
            "No charts can be generated yet. Map a revenue/amount column, "
            "and map a date, product or country column where available."
        )
        return

    for key in ("monthly", "countries", "products", "distribution"):
        if key in charts:
            st.plotly_chart(charts[key], use_container_width=True)


def render_mapping_controls(dataframe: pd.DataFrame) -> dict[str, str | None]:
    """Allow users to correct automatic column detection for any dataset."""
    mapping = get_column_mapping(dataframe)
    dataset_token = str(st.session_state.get("active_dataset_token", "active"))
    safe_token = hashlib.sha1(dataset_token.encode("utf-8")).hexdigest()[:10]

    st.markdown("#### Confirm column mapping")
    st.caption(
        "InsightFlow detects common fields automatically. Correct the mapping "
        "if your uploaded dataset uses different column names."
    )

    options = ["Not mapped"] + [str(column) for column in dataframe.columns]
    updated_mapping: dict[str, str | None] = {}
    fields = list(COLUMN_LABELS.items())

    for start in range(0, len(fields), 2):
        pair = fields[start:start + 2]
        cols = st.columns(2)
        for container, (field, label) in zip(cols, pair):
            current = mapping.get(field)
            default_option = current if current in options else "Not mapped"
            selected = container.selectbox(
                label,
                options,
                index=options.index(default_option),
                key=f"mapping_{safe_token}_{field}",
            )
            updated_mapping[field] = None if selected == "Not mapped" else selected

    st.session_state["column_mapping"] = updated_mapping
    st.session_state["column_mapping_token"] = dataset_token
    return updated_mapping


def render_analysis_tables(results: dict[str, Any]) -> None:
    if "kpis" in results:
        st.subheader("Business KPI Results")
        kpis = results["kpis"]
        values = pd.DataFrame([
            {"Metric": "Total rows", "Value": kpis["total_rows"]},
            {"Metric": "Revenue / amount", "Value": kpis["total_revenue"]},
            {"Metric": "Orders / transactions", "Value": kpis["total_orders"]},
            {"Metric": "Unique customers", "Value": kpis["total_customers"]},
            {"Metric": "Units / quantity", "Value": kpis["total_units"]},
            {"Metric": "Average amount per order", "Value": kpis["average_order_value"]},
        ])
        st.dataframe(values, use_container_width=True, hide_index=True)

    for key, title in (
        ("products", "Top Products / Categories"),
        ("countries", "Country / Region Revenue"),
        ("monthly", "Monthly Revenue / Amount"),
        ("statistics", "Descriptive Statistics"),
        ("outliers", "Outlier Analysis"),
        ("correlation", "Correlation Matrix"),
    ):
        value = results.get(key)
        if isinstance(value, pd.DataFrame) and not value.empty:
            st.subheader(title)
            st.dataframe(value, use_container_width=True)


def make_download_button_for_report(
    dataframe: pd.DataFrame,
    mapping: dict[str, str | None],
    label: str = "Generate and download PDF report",
    key: str = "active_dataset_pdf",
) -> None:
    if st.button(label, type="primary", key=f"generate_{key}"):
        with st.spinner("Generating a report for the active dataset..."):
            report_bytes = build_pdf_report(dataframe, mapping)
            st.session_state["last_report_bytes"] = report_bytes
            st.session_state["last_report_dataset_token"] = st.session_state["active_dataset_token"]
        st.success("Report generated successfully.")

    report_bytes = st.session_state.get("last_report_bytes")
    report_token = st.session_state.get("last_report_dataset_token")
    current_token = st.session_state.get("active_dataset_token")

    if report_bytes and report_token == current_token:
        st.download_button(
            "Download PDF report",
            data=report_bytes,
            file_name=f"insightflow_{Path(st.session_state['active_dataset_name']).stem}_report.pdf",
            mime="application/pdf",
            key=f"download_{key}",
        )


# ============================================================================
# 10. SIDEBAR NAVIGATION AND DATASET SOURCE STATUS
# ============================================================================

st.sidebar.title("📊 InsightFlow")
st.sidebar.caption("Multi-Agent Data Analytics Platform")

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Data Explorer",
        "Analytics Dashboard",
        "Statistical Insights",
        "Analyst Assistant",
        "Reports",
        "About Project",
    ],
)

st.sidebar.divider()

if st.session_state["active_data_source"] == "upload":
    st.sidebar.success(
        f"Active dataset: {st.session_state['active_dataset_name']}"
    )
    st.sidebar.caption("Source: Uploaded CSV / Excel")
    st.sidebar.button(
        "Switch to MySQL Online Retail",
        on_click=switch_to_mysql,
        use_container_width=True,
    )
else:
    st.sidebar.success("Database: insightflow_db")
    st.sidebar.caption("Dataset: Online Retail (MySQL)")

st.sidebar.divider()
st.sidebar.caption("InsightFlow | Data Analytics Portfolio Project")


# ============================================================================
# 11. OVERVIEW PAGE
# ============================================================================

if page == "Overview":
    st.title("InsightFlow – Business Analytics")
    st.markdown(
        "Explore your active dataset, calculate business KPIs, discover trends, "
        "perform statistical analysis and generate reports."
    )

    try:
        dataframe, mapping, work = get_dataset_context()
        st.caption(
            f"Active dataset: {st.session_state['active_dataset_name']} "
            f"| {len(dataframe):,} rows | {len(dataframe.columns):,} columns"
        )
        st.subheader("Business Performance")
        show_kpi_metrics(work)

        st.divider()
        st.subheader("Project Capabilities")
        c1, c2, c3 = st.columns(3)
        c1.info("**Data Analytics**\n\nData cleaning, EDA and business KPIs.")
        c2.info("**Business Intelligence**\n\nInteractive charts and reports.")
        c3.info("**Agent Orchestration**\n\nLangGraph analytical workflow.")

        st.divider()
        st.subheader("Dataset Trends")
        show_dataset_charts(dataframe, mapping)

    except Exception as error:
        st.warning(
            "No dataset is available. Open Data Explorer to upload a CSV or "
            "Excel file, or check your local MySQL connection."
        )
        st.caption(str(error))


# ============================================================================
# 12. DATA EXPLORER PAGE
# ============================================================================

elif page == "Data Explorer":
    st.title("Data Explorer")
    st.write(
        "Upload a CSV or Excel dataset. The selected dataset will become the "
        "active source for every data-dependent page in this session."
    )

    uploaded_file = st.file_uploader(
        "Upload CSV or Excel",
        type=["csv", "xlsx"],
        key="dataset_uploader",
        help="The upload is kept in this Streamlit session and does not overwrite MySQL.",
    )

    if uploaded_file is not None:
        try:
            uploaded_df = activate_uploaded_dataset(uploaded_file)
            st.success(
                f"{uploaded_file.name} is now the active dataset for all pages."
            )
        except Exception as error:
            st.error(f"Dataset upload failed: {error}")
            uploaded_df = None
    else:
        uploaded_df = None

    try:
        dataframe = get_active_dataset()
        mapping = get_column_mapping(dataframe)
        work = prepare_analytics_dataframe(dataframe, mapping)

        st.divider()
        st.subheader("Currently Active Dataset")
        st.write(f"**Name:** {st.session_state['active_dataset_name']}")
        st.write(f"**Source:** {st.session_state['active_data_source']}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Rows", f"{len(dataframe):,}")
        c2.metric("Columns", f"{len(dataframe.columns):,}")
        c3.metric("Duplicate Rows", f"{int(dataframe.duplicated().sum()):,}")
        c4.metric("Missing Cells", f"{int(dataframe.isna().sum().sum()):,}")

        st.subheader("Dataset Preview")
        st.dataframe(dataframe.head(100), use_container_width=True)

        st.subheader("Data Quality Analysis")
        quality = pd.DataFrame({
            "Data Type": dataframe.dtypes.astype(str),
            "Missing Values": dataframe.isna().sum(),
            "Missing Percentage": (dataframe.isna().mean() * 100).round(2),
            "Unique Values": dataframe.nunique(dropna=True),
        })
        st.dataframe(quality, use_container_width=True)

        with st.expander("Confirm or change column mapping", expanded=True):
            mapping = render_mapping_controls(dataframe)

        work = prepare_analytics_dataframe(dataframe, mapping)
        st.subheader("Detected Analytical Fields")
        mapping_view = pd.DataFrame([
            {"Analytical Field": COLUMN_LABELS[field], "Selected Column": mapping.get(field) or "Not mapped"}
            for field in COLUMN_LABELS
        ])
        st.dataframe(mapping_view, use_container_width=True, hide_index=True)

        with st.expander("Descriptive Statistics"):
            st.dataframe(dataframe.describe(include="all").T, use_container_width=True)

        st.caption(
            "Uploaded data is held in Streamlit session state. It does not "
            "replace or modify the insightflow_db MySQL table."
        )

    except Exception as error:
        st.info(
            "No MySQL dataset is available yet. Upload a CSV or Excel file above "
            "to continue without a local database connection."
        )
        st.caption(str(error))


# ============================================================================
# 13. ANALYTICS DASHBOARD PAGE
# ============================================================================

elif page == "Analytics Dashboard":
    st.title("Analytics Dashboard")

    try:
        dataframe, mapping, work = get_dataset_context()
        st.caption(f"Active dataset: {st.session_state['active_dataset_name']}")
        show_kpi_metrics(work)
        st.divider()
        show_dataset_charts(dataframe, mapping)

        with st.expander("View underlying analytical tables"):
            results = build_analysis_results(dataframe, mapping)
            render_analysis_tables(results)

    except Exception as error:
        st.warning("Unable to build the dashboard. Upload a dataset or check MySQL.")
        st.caption(str(error))


# ============================================================================
# 14. STATISTICAL INSIGHTS PAGE
# ============================================================================

elif page == "Statistical Insights":
    st.title("Statistical Insights")

    try:
        dataframe, mapping, work = get_dataset_context()
        st.caption(f"Analysing: {st.session_state['active_dataset_name']}")
        stats, outliers, correlation = dataset_statistics(dataframe, work, mapping)

        if stats.empty:
            st.info("No suitable numeric columns were detected for statistical analysis.")
        else:
            st.subheader("Descriptive Statistics")
            st.dataframe(stats, use_container_width=True)

            if not outliers.empty:
                st.subheader("Outlier Analysis (IQR Method)")
                st.dataframe(outliers, use_container_width=True)
                st.bar_chart(outliers.set_index("Column")["Outlier_Count"])

            if not correlation.empty:
                st.subheader("Correlation Matrix")
                fig = px.imshow(
                    correlation,
                    text_auto=".2f",
                    aspect="auto",
                    title="Pearson Correlation Heatmap",
                    color_continuous_midpoint=0,
                )
                st.plotly_chart(fig, use_container_width=True)

        st.caption(
            "Outliers are statistical flags for investigation; they are not "
            "automatically deleted. Correlation does not establish causation."
        )

    except Exception as error:
        st.warning("Statistical analysis is unavailable for the current source.")
        st.caption(str(error))


# ============================================================================
# 15. ANALYST ASSISTANT PAGE: LANGGRAPH USES THE ACTIVE DATAFRAME
# ============================================================================

elif page == "Analyst Assistant":
    st.title("InsightFlow Analyst Assistant")
    st.caption(
        "Dataset-aware LangGraph workflow. This version uses deterministic "
        "question classification and calculated results; it is not yet an "
        "LLM-powered assistant."
    )

    try:
        dataframe, mapping, _ = get_dataset_context()
        st.info(
            f"The assistant will analyse **{st.session_state['active_dataset_name']}** "
            f"({len(dataframe):,} rows)."
        )

        question = st.text_area(
            "Ask a business question",
            placeholder=(
                "Examples: Which country generated the highest revenue? "
                "Show monthly sales trends. Identify outliers."
            ),
            height=110,
            key="assistant_question",
        )

        if st.button("Run Analysis", type="primary"):
            if not question.strip():
                st.warning("Please enter a business question.")
            else:
                with st.spinner("LangGraph is analysing the active dataset..."):
                    result = ACTIVE_DATASET_WORKFLOW.invoke({
                        "question": question.strip(),
                        "dataframe": dataframe,
                        "mapping": mapping,
                    })
                st.session_state["last_assistant_result"] = result
                st.session_state["last_assistant_dataset_token"] = st.session_state["active_dataset_token"]

        result = st.session_state.get("last_assistant_result")
        result_token = st.session_state.get("last_assistant_dataset_token")
        current_token = st.session_state.get("active_dataset_token")

        if result and result_token == current_token:
            st.success(result.get("status", "Analysis completed."))
            st.subheader("Selected Analytical Tasks")
            st.json(result.get("tasks", {}))
            render_analysis_tables(result)

            tasks = result.get("tasks", {})
            if tasks.get("visualization"):
                st.subheader("Relevant Visualizations")
                show_dataset_charts(dataframe, mapping)

            if result.get("report_bytes"):
                st.download_button(
                    "Download report generated by the assistant",
                    data=result["report_bytes"],
                    file_name="insightflow_active_dataset_report.pdf",
                    mime="application/pdf",
                    type="primary",
                )

    except Exception as error:
        st.warning("The Analyst Assistant could not access the active dataset.")
        st.caption(str(error))


# ============================================================================
# 16. REPORTS PAGE: GENERATE REPORT FOR THE ACTIVE DATASET
# ============================================================================

elif page == "Reports":
    st.title("Reports Centre")
    st.write("Generate a fresh report from the currently active dataset.")

    try:
        dataframe, mapping, _ = get_dataset_context()
        st.info(
            f"Report source: **{st.session_state['active_dataset_name']}** "
            f"({len(dataframe):,} rows)"
        )

        make_download_button_for_report(
            dataframe,
            mapping,
            label="Generate report for active dataset",
            key="reports_page",
        )

        st.divider()
        st.subheader("Download Interactive Charts")
        charts = create_dataset_charts(dataframe, mapping)
        if not charts:
            st.info("No charts are available. Check the column mapping in Data Explorer.")
        else:
            for chart_name, figure in charts.items():
                st.write(figure.layout.title.text or chart_name)
                st.download_button(
                    f"Download {chart_name} chart as HTML",
                    data=figure.to_html(full_html=True, include_plotlyjs="cdn"),
                    file_name=f"{chart_name}_chart.html",
                    mime="text/html",
                    key=f"download_chart_{chart_name}",
                )
                with st.expander(f"Preview {chart_name} chart"):
                    st.plotly_chart(figure, use_container_width=True)

    except Exception as error:
        st.warning("Reports are unavailable until a dataset is selected.")
        st.caption(str(error))


# ============================================================================
# 17. ABOUT PROJECT PAGE
# ============================================================================

elif page == "About Project":
    st.title("About InsightFlow")
    st.markdown(
        "InsightFlow is a portfolio project demonstrating practical Data "
        "Analytics, business intelligence and multi-agent workflow orchestration."
    )

    try:
        dataframe = get_active_dataset()
        st.subheader("Currently Selected Dataset")
        c1, c2, c3 = st.columns(3)
        c1.metric("Dataset", st.session_state["active_dataset_name"])
        c2.metric("Rows", f"{len(dataframe):,}")
        c3.metric("Columns", f"{len(dataframe.columns):,}")
    except Exception:
        st.info("No dataset selected. Upload a CSV or Excel file in Data Explorer.")

    st.subheader("Technology Stack")
    st.write(
        "Python · Pandas · NumPy · MySQL · SQLAlchemy · Statistics · "
        "Plotly · Streamlit · LangGraph · Git · GitHub"
    )

    st.subheader("Fresher Data Analyst Skills Demonstrated")
    skill_groups = {
        "Data preparation": [
            "CSV / Excel ingestion", "Data type handling", "Missing-value profiling",
            "Duplicate detection", "Data cleaning and transformation",
        ],
        "SQL and databases": [
            "SELECT, WHERE, GROUP BY and ORDER BY", "Aggregations and DISTINCT counts",
            "MySQL database connectivity", "Python-to-MySQL ETL",
        ],
        "Analytics and statistics": [
            "Exploratory Data Analysis", "Business KPI calculations",
            "Mean, median and standard deviation", "IQR outlier detection",
            "Correlation analysis",
        ],
        "Business intelligence and delivery": [
            "Interactive dashboards", "Trend and category analysis",
            "Automated PDF reporting", "Workflow orchestration",
            "GitHub and cloud deployment preparation",
        ],
    }

    for group_name, skills in skill_groups.items():
        st.markdown(f"**{group_name}**")
        st.write(" · ".join(skills))

    st.subheader("Project Data and Methodology")
    st.write(
        "The application calculates results from the active dataset. "
        "When a CSV or Excel file is uploaded, it becomes the active dataset "
        "for Overview, Dashboard, Statistical Insights, Analyst Assistant "
        "and Reports in the current Streamlit session. Uploads do not overwrite "
        "the local MySQL database."
    )


# ============================================================================
# 18. FOOTER
# ============================================================================

st.sidebar.divider()
st.sidebar.caption("InsightFlow | Multi-Agent Data Analytics Portfolio Project")
