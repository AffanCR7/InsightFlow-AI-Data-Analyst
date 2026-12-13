
import pandas as pd

from pathlib import Path
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)

from agents.sql_agent import (
    get_sales_kpis,
    get_top_products,
    get_country_revenue,
    get_monthly_revenue
)


# Report locations
REPORT_DIR = Path("reports")
CHART_DIR = REPORT_DIR / "visualizations"

REPORT_DIR.mkdir(exist_ok=True)


# 1. Formatting functions
def format_number(value):

    if pd.isna(value):
        return "N/A"

    return f"{float(value):,.2f}"


def create_table(data, widths=None):

    table = Table(
        data,
        colWidths=widths,
        repeatRows=1
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0),
         colors.HexColor("#1F4E78")),

        ("TEXTCOLOR", (0, 0), (-1, 0),
         colors.white),

        ("GRID", (0, 0), (-1, -1),
         0.5, colors.grey),

        ("ALIGN", (0, 0), (-1, -1), "LEFT"),

        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

        ("FONTSIZE", (0, 0), (-1, -1), 8),

        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),

        ("TOPPADDING", (0, 0), (-1, -1), 7)
    ]))

    return table


# 2. Generate report
def generate_report():

    print("\n========== REPORTING AGENT ==========")

    # Retrieve SQL results
    kpis = get_sales_kpis()
    products = get_top_products(10)
    countries = get_country_revenue()
    monthly = get_monthly_revenue()

    # Read statistical reports
    stats = pd.read_csv(
        REPORT_DIR / "statistical_summary.csv",
        index_col=0
    )

    outliers = pd.read_csv(
        REPORT_DIR / "outlier_report.csv"
    )

    correlation = pd.read_csv(
        REPORT_DIR / "correlation_matrix.csv",
        index_col=0
    )

    # Create PDF
    pdf_path = REPORT_DIR / "insightflow_sales_report.pdf"

    document = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=35,
        leftMargin=35,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        textColor=colors.HexColor("#1F4E78")
    )

    story = []

    # 3. Report title
    story.append(
        Paragraph(
            "INSIGHTFLOW - SALES PERFORMANCE REPORT",
            title_style
        )
    )

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            f"Generated on: {datetime.now():%d-%m-%Y %H:%M}",
            styles["Normal"]
        )
    )

    story.append(Spacer(1, 20))

    # 4. Business KPIs
    story.append(
        Paragraph("1. BUSINESS KPI SUMMARY", styles["Heading2"])
    )

    kpi_data = [
        ["Metric", "Value"],
        ["Total Revenue", format_number(kpis["Total_Revenue"])],
        ["Total Orders", format_number(kpis["Total_Orders"])],
        ["Unique Customers", format_number(kpis["Total_Customers"])],
        ["Total Units Sold", format_number(kpis["Total_Units_Sold"])],
        ["Average Order Value",
         format_number(kpis["Average_Order_Value"])]
    ]

    story.append(create_table(kpi_data, [250, 230]))
    story.append(Spacer(1, 18))

    # 5. Top products
    story.append(
        Paragraph("2. TOP 10 PRODUCTS BY REVENUE", styles["Heading2"])
    )

    product_data = [
        ["Stock Code", "Description", "Revenue"]
    ]

    for product in products:

        product_data.append([
            str(product["StockCode"] or ""),
            str(product["Description"] or "Unknown"),
            format_number(product["Total_Revenue"])
        ])

    story.append(
        create_table(product_data, [85, 270, 125])
    )

    story.append(Spacer(1, 18))

    # 6. Country revenue
    story.append(
        Paragraph("3. COUNTRY-WISE REVENUE", styles["Heading2"])
    )

    country_data = [["Country", "Revenue"]]

    for country in countries:

        country_data.append([
            str(country["Country"]),
            format_number(country["Total_Revenue"])
        ])

    story.append(
        create_table(country_data, [300, 180])
    )

    story.append(Spacer(1, 18))

    # 7. Monthly revenue
    story.append(
        Paragraph("4. MONTHLY REVENUE ANALYSIS", styles["Heading2"])
    )

    monthly_data = [["Month", "Revenue"]]

    for month in monthly:

        monthly_data.append([
            str(month["Month"]),
            format_number(month["Monthly_Revenue"])
        ])

    story.append(
        create_table(monthly_data, [240, 240])
    )

    story.append(Spacer(1, 18))

    # 8. Statistical summary
    story.append(
        Paragraph("5. STATISTICAL ANALYSIS", styles["Heading2"])
    )

    stats_data = [
        ["Variable", "Mean", "Median", "Std. Dev.", "Maximum"]
    ]

    for variable, row in stats.iterrows():

        stats_data.append([
            str(variable),
            format_number(row["mean"]),
            format_number(row["median"]),
            format_number(row["std"]),
            format_number(row["max"])
        ])

    story.append(
        create_table(
            stats_data,
            [95, 95, 95, 100, 95]
        )
    )

    story.append(Spacer(1, 18))

    # 9. Outlier analysis
    story.append(
        Paragraph("6. OUTLIER ANALYSIS", styles["Heading2"])
    )

    outlier_data = [[
        "Variable",
        "Outlier Count",
        "Percentage"
    ]]

    for _, row in outliers.iterrows():

        outlier_data.append([
            str(row["Column"]),
            str(int(row["Outlier_Count"])),
            f'{row["Outlier_Percentage"]:.2f}%'
        ])

    story.append(
        create_table(outlier_data, [180, 150, 150])
    )

    story.append(Spacer(1, 18))

    # 10. Correlation analysis
    story.append(
        Paragraph("7. CORRELATION MATRIX", styles["Heading2"])
    )

    correlation_data = [
        ["Variable"] + [str(col) for col in correlation.columns]
    ]

    for variable, row in correlation.iterrows():

        correlation_data.append(
            [str(variable)] +
            [format_number(value) for value in row]
        )

    story.append(
        create_table(
            correlation_data,
            [130, 116, 116, 116]
        )
    )

    story.append(Spacer(1, 18))

    # 11. Business findings
    story.append(
        Paragraph("8. KEY BUSINESS FINDINGS", styles["Heading2"])
    )

    top_country = countries[0]
    top_product = products[0]
    top_month = max(
        monthly,
        key=lambda item: float(item["Monthly_Revenue"])
    )

    country_share = (
        float(top_country["Total_Revenue"])
        / float(kpis["Total_Revenue"])
    ) * 100

    findings = [
        f"Highest revenue country: "
        f'{top_country["Country"]} '
        f"({format_number(top_country['Total_Revenue'])}).",

        f"Revenue contribution of the leading country: "
        f"{country_share:.2f}% of total revenue.",

        f"Highest revenue-generating product entry: "
        f'{top_product["Description"]}.',

        f"Highest revenue month: "
        f'{top_month["Month"]} '
        f"({format_number(top_month['Monthly_Revenue'])}).",

        "Outlier observations are flagged for further "
        "investigation, not automatically removed."
    ]

    for finding in findings:

        story.append(
            Paragraph(f"- {finding}", styles["Normal"])
        )

        story.append(Spacer(1, 6))

    # 12. Interactive chart references
    story.append(Spacer(1, 12))

    story.append(
        Paragraph("9. INTERACTIVE VISUALIZATIONS", styles["Heading2"])
    )

    chart_files = [
        "monthly_revenue.html",
        "top_products.html",
        "country_revenue.html",
        "revenue_distribution.html"
    ]

    for chart in chart_files:

        chart_path = CHART_DIR / chart

        status = (
            "Available"
            if chart_path.exists()
            else "Not found"
        )

        story.append(
            Paragraph(
                f"{chart} - {status}",
                styles["Normal"]
            )
        )

    # Build PDF
    document.build(story)

    print("\nPDF report generated successfully!")
    print("Report location:", pdf_path)

    print("\nREPORTING AGENT EXECUTED SUCCESSFULLY!")


if __name__ == "__main__":
    generate_report()
