from __future__ import annotations

import json
import logging
import random
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
REJECTED = DATA / "rejected"
OUTPUTS = DATA / "outputs"
DATABASE = DATA / "database"
REPORTS = ROOT / "reports"
LOGS = ROOT / "logs"
SQL = ROOT / "sql"
DB_PATH = DATABASE / "customer_ops.db"


@dataclass
class QualityResult:
    clean: pd.DataFrame
    rejected: pd.DataFrame
    metrics: dict


def ensure_dirs() -> None:
    for directory in [RAW, PROCESSED, REJECTED, OUTPUTS, DATABASE, REPORTS, LOGS, SQL]:
        directory.mkdir(parents=True, exist_ok=True)


def configure_logger() -> logging.Logger:
    logger = logging.getLogger("customer_ops_pipeline")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    file_handler = logging.FileHandler(LOGS / "pipeline.log")
    file_handler.setFormatter(formatter)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    logger.addHandler(stream_handler)
    return logger


def generate_sample_data() -> None:
    random.seed(42)
    start = datetime(2026, 1, 1)

    customers = []
    industries = ["retail", "manufacturing", "healthcare", "financial_services", "education"]
    plans = ["starter", "professional", "enterprise"]
    for idx in range(1, 121):
        customer_id = f"CUST-{idx:04d}"
        customers.append(
            {
                "customer_id": customer_id,
                "customer_name": f"Customer {idx:04d}",
                "industry": random.choice(industries),
                "plan": random.choice(plans),
                "signup_date": (start + timedelta(days=random.randint(0, 70))).date().isoformat(),
                "account_owner": random.choice(["Nika", "Reza", "Sara", "Omid"]),
                "status": random.choice(["active", "active", "active", "trial", "churned"]),
            }
        )
    customers.extend([{**customers[5]}, {**customers[8], "status": "unknown"}])

    leads = []
    for idx in range(1, 180):
        leads.append(
            {
                "lead_id": f"LEAD-{idx:05d}",
                "company_name": f"Lead Company {idx:05d}",
                "industry": random.choice(industries),
                "source": random.choice(["website", "referral", "event", "linkedin", "partner"]),
                "created_date": (start + timedelta(days=random.randint(0, 90))).date().isoformat(),
                "stage": random.choice(["new", "qualified", "demo", "proposal", "won", "lost"]),
                "estimated_value": round(random.uniform(1200, 42000), 2),
            }
        )
    leads.append({**leads[1], "lead_id": leads[1]["lead_id"]})
    leads.append({**leads[2], "estimated_value": -500})

    invoices = []
    invoice_id = 1
    for customer in customers[:120]:
        months = random.randint(1, 3)
        for month in range(months):
            amount = {"starter": 350, "professional": 1200, "enterprise": 3800}[customer["plan"]]
            invoices.append(
                {
                    "invoice_id": f"INV-{invoice_id:06d}",
                    "customer_id": customer["customer_id"],
                    "invoice_date": (datetime(2026, 1, 31) + timedelta(days=30 * month)).date().isoformat(),
                    "due_date": (datetime(2026, 2, 14) + timedelta(days=30 * month)).date().isoformat(),
                    "amount": round(amount * random.uniform(0.9, 1.2), 2),
                    "currency": "CAD",
                    "payment_status": random.choice(["paid", "paid", "paid", "open", "overdue"]),
                }
            )
            invoice_id += 1
    invoices.append({**invoices[0], "invoice_id": "INV-BAD-001", "customer_id": "CUST-9999"})
    invoices.append({**invoices[2], "invoice_id": "INV-BAD-002", "amount": -25})

    tickets = []
    priorities = ["low", "medium", "high", "urgent"]
    categories = ["bug", "integration", "billing", "training", "data_quality"]
    for idx in range(1, 260):
        customer = random.choice(customers[:120])
        created = start + timedelta(days=random.randint(0, 95), hours=random.randint(0, 23))
        resolved = created + timedelta(hours=random.randint(2, 96))
        tickets.append(
            {
                "ticket_id": f"TCK-{idx:06d}",
                "customer_id": customer["customer_id"],
                "created_at": created.isoformat(),
                "resolved_at": resolved.isoformat() if random.random() > 0.15 else "",
                "priority": random.choice(priorities),
                "category": random.choice(categories),
                "status": random.choice(["open", "resolved", "resolved", "waiting_customer"]),
                "csat_score": random.choice([1, 2, 3, 4, 5, ""]),
            }
        )
    tickets.append({**tickets[0], "ticket_id": "TCK-BAD-001", "priority": "critical"})
    tickets.append({**tickets[3], "ticket_id": "TCK-BAD-002", "customer_id": "CUST-9999"})

    usage = []
    event_id = 1
    event_types = ["login", "report_run", "api_call", "dashboard_view", "export"]
    for customer in customers[:120]:
        for _ in range(random.randint(8, 28)):
            usage.append(
                {
                    "event_id": f"USE-{event_id:07d}",
                    "customer_id": customer["customer_id"],
                    "event_ts": (start + timedelta(days=random.randint(0, 95), minutes=random.randint(0, 1440))).isoformat(),
                    "event_type": random.choice(event_types),
                    "user_count": random.randint(1, 18),
                }
            )
            event_id += 1
    usage.append({**usage[10], "event_id": usage[10]["event_id"]})
    usage.append({**usage[12], "event_id": "USE-BAD-001", "user_count": -3})

    pd.DataFrame(customers).to_csv(RAW / "customers.csv", index=False)
    pd.DataFrame(leads).to_csv(RAW / "crm_leads.csv", index=False)
    pd.DataFrame(invoices).to_csv(RAW / "invoices.csv", index=False)
    pd.DataFrame(tickets).to_json(RAW / "support_tickets.json", orient="records", indent=2)
    pd.DataFrame(usage).to_csv(RAW / "product_usage.csv", index=False)


def append_reason(df: pd.DataFrame, mask: pd.Series, reason: str) -> None:
    df.loc[mask, "_reject_reason"] = (
        df.loc[mask, "_reject_reason"].where(df.loc[mask, "_reject_reason"].eq(""), df.loc[mask, "_reject_reason"] + ";")
        + reason
    )


def reject_rows(df: pd.DataFrame, source_name: str, key: str) -> QualityResult:
    rejected_rows = df[df["_reject_reason"].ne("")].copy()
    clean_rows = df[df["_reject_reason"].eq("")].drop(columns=["_reject_reason"]).copy()
    rejected_at = datetime.now(timezone.utc).isoformat()
    rejected = pd.DataFrame(
        [
            {
                "source_name": source_name,
                "record_key": str(row.get(key, "")),
                "reject_reason": row["_reject_reason"],
                "raw_payload": json.dumps(row.drop(labels=["_reject_reason"]).to_dict(), default=str),
                "rejected_at": rejected_at,
            }
            for _, row in rejected_rows.iterrows()
        ]
    )
    return QualityResult(
        clean_rows,
        rejected,
        {
            "source_name": source_name,
            "rows_read": int(len(df)),
            "rows_clean": int(len(clean_rows)),
            "rows_rejected": int(len(rejected)),
            "reject_rate": float(len(rejected) / len(df)) if len(df) else 0,
        },
    )


def validate_customers(df: pd.DataFrame) -> QualityResult:
    work = df.copy()
    work["_reject_reason"] = ""
    append_reason(work, work["customer_id"].isna(), "customer_id_missing")
    append_reason(work, work.duplicated("customer_id", keep=False), "duplicate_customer_id")
    append_reason(work, ~work["status"].isin(["active", "trial", "churned"]), "invalid_customer_status")
    work["signup_date"] = pd.to_datetime(work["signup_date"], errors="coerce")
    append_reason(work, work["signup_date"].isna(), "signup_date_invalid")
    return reject_rows(work, "customers", "customer_id")


def validate_leads(df: pd.DataFrame) -> QualityResult:
    work = df.copy()
    work["_reject_reason"] = ""
    append_reason(work, work.duplicated("lead_id", keep=False), "duplicate_lead_id")
    append_reason(work, ~work["stage"].isin(["new", "qualified", "demo", "proposal", "won", "lost"]), "invalid_stage")
    work["created_date"] = pd.to_datetime(work["created_date"], errors="coerce")
    work["estimated_value"] = pd.to_numeric(work["estimated_value"], errors="coerce")
    append_reason(work, work["created_date"].isna(), "created_date_invalid")
    append_reason(work, work["estimated_value"].isna() | work["estimated_value"].lt(0), "invalid_estimated_value")
    return reject_rows(work, "crm_leads", "lead_id")


def validate_invoices(df: pd.DataFrame, valid_customers: set[str]) -> QualityResult:
    work = df.copy()
    work["_reject_reason"] = ""
    append_reason(work, work.duplicated("invoice_id", keep=False), "duplicate_invoice_id")
    append_reason(work, ~work["customer_id"].isin(valid_customers), "unknown_customer_id")
    append_reason(work, ~work["payment_status"].isin(["paid", "open", "overdue"]), "invalid_payment_status")
    work["invoice_date"] = pd.to_datetime(work["invoice_date"], errors="coerce")
    work["due_date"] = pd.to_datetime(work["due_date"], errors="coerce")
    work["amount"] = pd.to_numeric(work["amount"], errors="coerce")
    append_reason(work, work["invoice_date"].isna(), "invoice_date_invalid")
    append_reason(work, work["due_date"].isna(), "due_date_invalid")
    append_reason(work, work["amount"].isna() | work["amount"].lt(0), "invalid_amount")
    return reject_rows(work, "invoices", "invoice_id")


def validate_tickets(df: pd.DataFrame, valid_customers: set[str]) -> QualityResult:
    work = df.copy()
    work["_reject_reason"] = ""
    append_reason(work, work.duplicated("ticket_id", keep=False), "duplicate_ticket_id")
    append_reason(work, ~work["customer_id"].isin(valid_customers), "unknown_customer_id")
    append_reason(work, ~work["priority"].isin(["low", "medium", "high", "urgent"]), "invalid_priority")
    append_reason(work, ~work["status"].isin(["open", "resolved", "waiting_customer"]), "invalid_ticket_status")
    work["created_at"] = pd.to_datetime(work["created_at"], errors="coerce")
    work["resolved_at"] = pd.to_datetime(work["resolved_at"], errors="coerce")
    work["csat_score"] = pd.to_numeric(work["csat_score"], errors="coerce")
    append_reason(work, work["created_at"].isna(), "created_at_invalid")
    append_reason(work, work["csat_score"].notna() & ~work["csat_score"].between(1, 5), "csat_out_of_range")
    return reject_rows(work, "support_tickets", "ticket_id")


def validate_usage(df: pd.DataFrame, valid_customers: set[str]) -> QualityResult:
    work = df.copy()
    work["_reject_reason"] = ""
    append_reason(work, work.duplicated("event_id", keep=False), "duplicate_event_id")
    append_reason(work, ~work["customer_id"].isin(valid_customers), "unknown_customer_id")
    append_reason(work, ~work["event_type"].isin(["login", "report_run", "api_call", "dashboard_view", "export"]), "invalid_event_type")
    work["event_ts"] = pd.to_datetime(work["event_ts"], errors="coerce")
    work["user_count"] = pd.to_numeric(work["user_count"], errors="coerce")
    append_reason(work, work["event_ts"].isna(), "event_ts_invalid")
    append_reason(work, work["user_count"].isna() | work["user_count"].lt(0), "invalid_user_count")
    return reject_rows(work, "product_usage", "event_id")


def build_tables(customers, leads, invoices, tickets, usage) -> dict[str, pd.DataFrame]:
    dim_customers = customers.copy()
    dim_customers["signup_date"] = pd.to_datetime(dim_customers["signup_date"]).dt.date.astype(str)

    fact_leads = leads.copy()
    fact_leads["created_date"] = pd.to_datetime(fact_leads["created_date"]).dt.date.astype(str)

    fact_invoices = invoices.copy()
    fact_invoices["invoice_date"] = pd.to_datetime(fact_invoices["invoice_date"]).dt.date.astype(str)
    fact_invoices["due_date"] = pd.to_datetime(fact_invoices["due_date"]).dt.date.astype(str)
    fact_invoices["invoice_month"] = pd.to_datetime(fact_invoices["invoice_date"]).dt.to_period("M").astype(str)

    fact_tickets = tickets.copy()
    fact_tickets["created_at"] = pd.to_datetime(fact_tickets["created_at"])
    fact_tickets["resolved_at"] = pd.to_datetime(fact_tickets["resolved_at"])
    fact_tickets["resolution_hours"] = ((fact_tickets["resolved_at"] - fact_tickets["created_at"]).dt.total_seconds() / 3600).round(2)
    fact_tickets["created_month"] = fact_tickets["created_at"].dt.to_period("M").astype(str)
    fact_tickets["created_at"] = fact_tickets["created_at"].astype(str)
    fact_tickets["resolved_at"] = fact_tickets["resolved_at"].astype(str)

    fact_usage = usage.copy()
    fact_usage["event_ts"] = pd.to_datetime(fact_usage["event_ts"])
    fact_usage["event_date"] = fact_usage["event_ts"].dt.date.astype(str)
    fact_usage["event_month"] = fact_usage["event_ts"].dt.to_period("M").astype(str)
    fact_usage["event_ts"] = fact_usage["event_ts"].astype(str)

    customer_health = build_customer_health(dim_customers, fact_invoices, fact_tickets, fact_usage)

    return {
        "dim_customers": dim_customers,
        "fact_leads": fact_leads,
        "fact_invoices": fact_invoices,
        "fact_support_tickets": fact_tickets,
        "fact_product_usage": fact_usage,
        "customer_health_scores": customer_health,
    }


def build_customer_health(customers, invoices, tickets, usage) -> pd.DataFrame:
    invoice_features = invoices.groupby("customer_id").agg(
        total_revenue=("amount", "sum"),
        overdue_invoices=("payment_status", lambda s: int((s == "overdue").sum())),
    ).reset_index()
    ticket_features = tickets.groupby("customer_id").agg(
        ticket_count=("ticket_id", "count"),
        urgent_ticket_count=("priority", lambda s: int((s == "urgent").sum())),
        avg_resolution_hours=("resolution_hours", "mean"),
        avg_csat=("csat_score", "mean"),
    ).reset_index()
    usage_features = usage.groupby("customer_id").agg(
        usage_events=("event_id", "count"),
        active_users_estimate=("user_count", "max"),
    ).reset_index()

    health = (
        customers[["customer_id", "customer_name", "industry", "plan", "status"]]
        .merge(invoice_features, on="customer_id", how="left")
        .merge(ticket_features, on="customer_id", how="left")
        .merge(usage_features, on="customer_id", how="left")
    )
    for column in ["total_revenue", "overdue_invoices", "ticket_count", "urgent_ticket_count", "avg_resolution_hours", "avg_csat", "usage_events", "active_users_estimate"]:
        health[column] = health[column].fillna(0)
    health["health_score"] = health.apply(calculate_health_score, axis=1).round(2)
    health["churn_risk_band"] = pd.cut(health["health_score"], bins=[-1, 55, 75, 100], labels=["high", "medium", "low"])
    health["score_created_at"] = datetime.now(timezone.utc).isoformat()
    return health


def calculate_health_score(row: pd.Series) -> float:
    score = 100.0
    score -= min(row["overdue_invoices"] * 12, 30)
    score -= min(row["urgent_ticket_count"] * 8, 24)
    score -= min(max(row["avg_resolution_hours"] - 24, 0) / 4, 20)
    score -= 12 if row["usage_events"] < 10 else 0
    score += min(row["avg_csat"] * 2, 10)
    return max(0, min(score, 100))


def write_schema() -> None:
    (SQL / "create_tables.sql").write_text(
        """
DROP TABLE IF EXISTS rejected_records;
DROP TABLE IF EXISTS customer_health_scores;
DROP TABLE IF EXISTS fact_product_usage;
DROP TABLE IF EXISTS fact_support_tickets;
DROP TABLE IF EXISTS fact_invoices;
DROP TABLE IF EXISTS fact_leads;
DROP TABLE IF EXISTS dim_customers;

CREATE TABLE dim_customers (
  customer_id TEXT PRIMARY KEY,
  customer_name TEXT NOT NULL,
  industry TEXT NOT NULL,
  plan TEXT NOT NULL,
  signup_date TEXT NOT NULL,
  account_owner TEXT NOT NULL,
  status TEXT NOT NULL
);

CREATE TABLE fact_leads (
  lead_id TEXT PRIMARY KEY,
  company_name TEXT NOT NULL,
  industry TEXT NOT NULL,
  source TEXT NOT NULL,
  created_date TEXT NOT NULL,
  stage TEXT NOT NULL,
  estimated_value REAL NOT NULL
);

CREATE TABLE fact_invoices (
  invoice_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  invoice_date TEXT NOT NULL,
  due_date TEXT NOT NULL,
  amount REAL NOT NULL,
  currency TEXT NOT NULL,
  payment_status TEXT NOT NULL,
  invoice_month TEXT NOT NULL
);

CREATE TABLE fact_support_tickets (
  ticket_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  resolved_at TEXT,
  priority TEXT NOT NULL,
  category TEXT NOT NULL,
  status TEXT NOT NULL,
  csat_score REAL,
  resolution_hours REAL,
  created_month TEXT NOT NULL
);

CREATE TABLE fact_product_usage (
  event_id TEXT PRIMARY KEY,
  customer_id TEXT NOT NULL,
  event_ts TEXT NOT NULL,
  event_type TEXT NOT NULL,
  user_count INTEGER NOT NULL,
  event_date TEXT NOT NULL,
  event_month TEXT NOT NULL
);

CREATE TABLE customer_health_scores (
  customer_id TEXT PRIMARY KEY,
  customer_name TEXT NOT NULL,
  industry TEXT NOT NULL,
  plan TEXT NOT NULL,
  status TEXT NOT NULL,
  total_revenue REAL NOT NULL,
  overdue_invoices INTEGER NOT NULL,
  ticket_count INTEGER NOT NULL,
  urgent_ticket_count INTEGER NOT NULL,
  avg_resolution_hours REAL,
  avg_csat REAL,
  usage_events INTEGER NOT NULL,
  active_users_estimate INTEGER NOT NULL,
  health_score REAL NOT NULL,
  churn_risk_band TEXT NOT NULL,
  score_created_at TEXT NOT NULL
);

CREATE TABLE rejected_records (
  rejected_id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_name TEXT NOT NULL,
  record_key TEXT,
  reject_reason TEXT NOT NULL,
  raw_payload TEXT NOT NULL,
  rejected_at TEXT NOT NULL
);

CREATE INDEX idx_invoices_customer_month ON fact_invoices(customer_id, invoice_month);
CREATE INDEX idx_tickets_customer_created ON fact_support_tickets(customer_id, created_at);
CREATE INDEX idx_usage_customer_date ON fact_product_usage(customer_id, event_date);
""".strip()
        + "\n",
        encoding="utf-8",
    )


def load_database(tables: dict[str, pd.DataFrame], rejected: pd.DataFrame) -> None:
    write_schema()
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript((SQL / "create_tables.sql").read_text(encoding="utf-8"))
        for table_name, df in tables.items():
            df.to_sql(table_name, conn, if_exists="append", index=False)
        rejected.to_sql("rejected_records", conn, if_exists="append", index=False)


def export_outputs() -> None:
    queries = {
        "dashboard_kpis": """
            SELECT
              (SELECT COUNT(*) FROM dim_customers) AS customers,
              (SELECT ROUND(SUM(amount), 2) FROM fact_invoices) AS revenue,
              (SELECT COUNT(*) FROM fact_support_tickets WHERE status != 'resolved') AS open_tickets,
              (SELECT COUNT(*) FROM customer_health_scores WHERE churn_risk_band = 'high') AS high_risk_customers,
              (SELECT COUNT(*) FROM rejected_records) AS rejected_records
        """,
        "monthly_revenue": """
            SELECT invoice_month, ROUND(SUM(amount), 2) AS revenue, COUNT(*) AS invoice_count
            FROM fact_invoices
            GROUP BY invoice_month
            ORDER BY invoice_month
        """,
        "support_sla_by_priority": """
            SELECT priority, COUNT(*) AS ticket_count, ROUND(AVG(resolution_hours), 2) AS avg_resolution_hours,
                   ROUND(AVG(csat_score), 2) AS avg_csat
            FROM fact_support_tickets
            GROUP BY priority
            ORDER BY ticket_count DESC
        """,
        "highest_churn_risk_customers": """
            SELECT customer_id, customer_name, plan, status, health_score, churn_risk_band,
                   overdue_invoices, urgent_ticket_count, usage_events
            FROM customer_health_scores
            ORDER BY health_score ASC
            LIMIT 25
        """,
        "lead_funnel_summary": """
            SELECT stage, COUNT(*) AS lead_count, ROUND(SUM(estimated_value), 2) AS pipeline_value
            FROM fact_leads
            GROUP BY stage
            ORDER BY pipeline_value DESC
        """,
    }
    with sqlite3.connect(DB_PATH) as conn:
        for name, query in queries.items():
            pd.read_sql_query(query, conn).to_csv(OUTPUTS / f"{name}.csv", index=False)


def write_quality_report(metrics: list[dict], counts: dict[str, int]) -> None:
    lines = ["# Customer Operations Analytics Data Quality Report", "", "## Source Metrics", ""]
    lines.append("| source_name | rows_read | rows_clean | rows_rejected | reject_rate |")
    lines.append("| --- | --- | --- | --- | --- |")
    for metric in metrics:
        lines.append(
            f"| {metric['source_name']} | {metric['rows_read']} | {metric['rows_clean']} | {metric['rows_rejected']} | {metric['reject_rate']:.3f} |"
        )
    lines.extend(["", "## Loaded Tables", "", "| table | row_count |", "| --- | --- |"])
    for table, count in counts.items():
        lines.append(f"| {table} | {count} |")
    lines.extend(["", "## Notes", "", "- Bad records are quarantined instead of silently dropped.", "- The same model can map to PostgreSQL, Snowflake, or Databricks Delta tables."])
    (REPORTS / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    ensure_dirs()
    logger = configure_logger()
    logger.info("Customer operations analytics pipeline started")
    generate_sample_data()

    customers = pd.read_csv(RAW / "customers.csv")
    leads = pd.read_csv(RAW / "crm_leads.csv")
    invoices = pd.read_csv(RAW / "invoices.csv")
    tickets = pd.read_json(RAW / "support_tickets.json")
    usage = pd.read_csv(RAW / "product_usage.csv")

    customer_result = validate_customers(customers)
    valid_customers = set(customer_result.clean["customer_id"])
    results = [
        customer_result,
        validate_leads(leads),
        validate_invoices(invoices, valid_customers),
        validate_tickets(tickets, valid_customers),
        validate_usage(usage, valid_customers),
    ]
    rejected = pd.concat([result.rejected for result in results if not result.rejected.empty], ignore_index=True)
    if rejected.empty:
        rejected = pd.DataFrame(columns=["source_name", "record_key", "reject_reason", "raw_payload", "rejected_at"])

    tables = build_tables(results[0].clean, results[1].clean, results[2].clean, results[3].clean, results[4].clean)
    for name, df in tables.items():
        df.to_csv(PROCESSED / f"{name}.csv", index=False)
    rejected.to_csv(REJECTED / "rejected_records.csv", index=False)

    load_database(tables, rejected)
    export_outputs()

    with sqlite3.connect(DB_PATH) as conn:
        counts = {
            table: int(pd.read_sql_query(f"SELECT COUNT(*) AS n FROM {table}", conn)["n"].iloc[0])
            for table in [*tables.keys(), "rejected_records"]
        }
    write_quality_report([result.metrics for result in results], counts)
    logger.info("Customer operations analytics pipeline completed successfully")


if __name__ == "__main__":
    main()

