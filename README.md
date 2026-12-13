@'
# InsightFlow - Multi-Agent AI Data Analyst

A Python-based Data Analytics application that helps users explore datasets, calculate business KPIs, perform statistical analysis, create interactive visualizations, and generate business reports.

## Project Overview

InsightFlow combines traditional Data Analytics techniques with multi-agent workflow orchestration.

Users can upload CSV or Excel datasets, inspect data quality, explore business performance, and generate analytical reports.

The application also supports a MySQL-based Online Retail dataset.

## Key Features

- CSV and Excel dataset upload
- Data exploration and quality analysis
- Missing-value and duplicate detection
- Business KPI calculations
- Sales and revenue analysis
- Statistical analysis and outlier detection
- Correlation analysis
- Interactive Plotly visualizations
- LangGraph-based analytical workflow
- Automated PDF report generation
- Streamlit web application

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Application development |
| Pandas | Data cleaning and analysis |
| NumPy | Numerical operations |
| MySQL 8 | Database management |
| SQLAlchemy | Database connectivity |
| PyMySQL | MySQL connectivity |
| SciPy | Statistical computing |
| Plotly | Interactive visualizations |
| Streamlit | Web application |
| LangGraph | Workflow orchestration |
| ReportLab | PDF report generation |
| Pytest | Automated testing |

## Project Architecture

1. Data Ingestion - CSV and Excel datasets.
2. Data Processing - Data inspection, cleaning, and transformation.
3. Database Integration - MySQL connectivity and SQL queries.
4. SQL Analyst - Business KPI and sales analysis.
5. Statistical Analyst - Descriptive statistics, outlier detection, and correlation.
6. Visualization Agent - Interactive charts.
7. Reporting Agent - Automated PDF reports.
8. LangGraph Orchestrator - Coordinates analytical tasks.
9. Streamlit Application - Interactive user interface.

## Project Structure

```text
InsightFlow_AI_Data_Analyst/
|
|-- agents/
|   |-- orchestrator.py
|   |-- sql_agent.py
|   |-- statistics_agent.py
|   |-- visualization_agent.py
|   |-- reporting_agent.py
|
|-- analysis/
|   |-- data_inspection.py
|   |-- data_cleaning.py
|   |-- eda.py
|
|-- database/
|   |-- db_connection.py
|   |-- load_data.py
|
|-- workflows/
|   |-- analyst_workflow.py
|
|-- app.py
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- README.md