# Customer Operations Analytics Data Quality Report

## Source Metrics

| source_name | rows_read | rows_clean | rows_rejected | reject_rate |
| --- | --- | --- | --- | --- |
| customers | 122 | 118 | 4 | 0.033 |
| crm_leads | 181 | 177 | 4 | 0.022 |
| invoices | 240 | 233 | 7 | 0.029 |
| support_tickets | 261 | 251 | 10 | 0.038 |
| product_usage | 2124 | 2078 | 46 | 0.022 |

## Loaded Tables

| table | row_count |
| --- | --- |
| dim_customers | 118 |
| fact_leads | 177 |
| fact_invoices | 233 |
| fact_support_tickets | 251 |
| fact_product_usage | 2078 |
| customer_health_scores | 118 |
| rejected_records | 71 |

## Notes

- Bad records are quarantined instead of silently dropped.
- The same model can map to PostgreSQL, Snowflake, or Databricks Delta tables.
