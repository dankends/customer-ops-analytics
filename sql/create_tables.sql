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
