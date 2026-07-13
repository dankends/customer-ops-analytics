# Customer Operations Analytics Pipeline

A Python + SQL pipeline that consolidates CRM leads, customer subscriptions, invoices, product usage events, and support tickets into a small analytics warehouse — giving a growing company a repeatable weekly view of revenue, customer health, support workload, and product adoption without manually joining spreadsheets.

Inspired by internal analytics work I did at a previous startup employer. **All data in this repository is synthetic** — it is generated in-code with a fixed random seed (`main.py`) using AI tools, so no real customer, revenue, or support information is present.

## What It Does

A single run of the pipeline:

1. **Generates/ingests raw sources** — CSV and JSON exports for customers, CRM leads, invoices, support tickets, and product usage events (`data/raw/`).
2. **Validates and quarantines** — per-source quality rules (missing keys, invalid dates, negative amounts, broken referential links); failing rows are diverted to `data/rejected/rejected_records.csv` with a reject reason instead of silently dropping.
3. **Models a warehouse** — cleans and conforms sources into dimension and fact tables (`dim_customers`, `fact_leads`, `fact_invoices`, `fact_support_tickets`, `fact_product_usage`) in SQLite, with DDL in `sql/create_tables.sql`.
4. **Scores customer health** — combines usage frequency, support burden, and payment behavior into a churn-risk score per customer.
5. **Exports BI-ready outputs** — monthly revenue, lead funnel summary, support SLA by priority, highest churn-risk customers, and dashboard KPIs (`data/outputs/`), formatted for direct Power BI consumption.
6. **Reports on itself** — writes a data-quality report (`reports/data_quality_report.md`) with per-source reject rates and loaded row counts, plus a full pipeline log.

## Technologies

- **Python 3.10+** — pandas for transformation, dataclasses, structured logging
- **SQLite** as the warehouse engine (PostgreSQL-style dimensional modeling)
- **SQL** — DDL and analytics queries in `sql/`
- **Power BI** as the downstream consumer of the exported datasets

## Repository Layout

```
customer-ops-analytics/
├── main.py                        # End-to-end pipeline: generate → validate → model → score → export
├── sql/
│   └── create_tables.sql          # Warehouse DDL
├── data/
│   ├── raw/                       # Synthetic source extracts (CSV/JSON)
│   └── outputs/                   # Power BI-ready result datasets
└── reports/
    └── data_quality_report.md     # Example quality report from a pipeline run
```

Generated at runtime (git-ignored): `data/database/customer_ops.db`, `data/processed/`, `data/rejected/`, `logs/`.

## Running It

```bash
pip install -r requirements.txt
python3 main.py
```

The pipeline is idempotent: it regenerates the synthetic sources, rebuilds the SQLite warehouse, and rewrites all outputs and reports on every run.

## Design Notes

- **Rejected-record handling over hard failures** — bad rows are quarantined with reasons, keeping the pipeline running while preserving an audit trail for data-quality follow-up.
- **Deterministic sample data** — a fixed random seed makes runs reproducible, which keeps the outputs reviewable in version control.
- **Clear evolution path** — the structure maps directly onto a production stack: Airflow for orchestration, dbt for the SQL modeling layer, cloud object storage for raw extracts, and scheduled Power BI refreshes.
