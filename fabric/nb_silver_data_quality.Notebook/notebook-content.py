# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "52fa3f95-17ff-4876-83a8-702c3f353794",
# META       "default_lakehouse_name": "lh_silver",
# META       "default_lakehouse_workspace_id": "ea2995f4-dc7a-45a3-af2d-dec430fe9342",
# META       "known_lakehouses": [
# META         {
# META           "id": "52fa3f95-17ff-4876-83a8-702c3f353794"
# META         }
# META       ]
# META     }
# META   }
# META }

# CELL ********************

import uuid
from datetime import datetime, timezone

run_id = str(uuid.uuid4())
run_at = datetime.now(timezone.utc)

def dup(table, key):
    return f"SELECT COUNT(*) FROM (SELECT {key} FROM {table} GROUP BY {key} HAVING COUNT(*) > 1)"

def orphan(child, child_col, parent, parent_col):
    return f"SELECT COUNT(*) FROM {child} c LEFT ANTI JOIN {parent} p ON c.{child_col} = p.{parent_col}"

def rule(table, failing_condition):
    return f"SELECT COUNT(*) FROM {table} WHERE {failing_condition}"

checks = [
    # (check_name, table, severity, sql that counts FAILING rows)
    ("duplicate_keys", "sales_orders",                    "error", dup("sales_orders", "order_id")),
    ("duplicate_keys", "sales_order_lines",               "error", dup("sales_order_lines", "order_line_id")),
    ("duplicate_keys", "sales_invoice_lines",             "error", dup("sales_invoice_lines", "invoice_line_id")),
    ("duplicate_keys", "purchasing_purchase_order_lines", "error", dup("purchasing_purchase_order_lines", "purchase_order_line_id")),

    ("orphan_customer",       "sales_orders",        "error", orphan("sales_orders", "customer_id", "sales_customers", "customer_id")),
    ("orphan_order",          "sales_order_lines",   "error", orphan("sales_order_lines", "order_id", "sales_orders", "order_id")),
    ("orphan_stock_item",     "sales_order_lines",   "error", orphan("sales_order_lines", "stock_item_id", "warehouse_stock_items", "stock_item_id")),
    ("orphan_customer",       "sales_invoices",      "error", orphan("sales_invoices", "customer_id", "sales_customers", "customer_id")),
    ("orphan_invoice",        "sales_invoice_lines", "error", orphan("sales_invoice_lines", "invoice_id", "sales_invoices", "invoice_id")),
    ("orphan_stock_item",     "sales_invoice_lines", "error", orphan("sales_invoice_lines", "stock_item_id", "warehouse_stock_items", "stock_item_id")),
    ("orphan_supplier",       "purchasing_purchase_orders",      "error", orphan("purchasing_purchase_orders", "supplier_id", "purchasing_suppliers", "supplier_id")),
    ("orphan_purchase_order", "purchasing_purchase_order_lines", "error", orphan("purchasing_purchase_order_lines", "purchase_order_id", "purchasing_purchase_orders", "purchase_order_id")),
    ("orphan_stock_item",     "purchasing_purchase_order_lines", "error", orphan("purchasing_purchase_order_lines", "stock_item_id", "warehouse_stock_items", "stock_item_id")),
    ("orphan_city",           "sales_customers",     "error", orphan("sales_customers", "delivery_city_id", "application_cities", "city_id")),
    ("orphan_supplier",       "excel_supplier_contracts", "error", orphan("excel_supplier_contracts", "supplier_id", "purchasing_suppliers", "supplier_id")),
    ("orphan_stock_group",    "excel_sales_budget",  "error", orphan("excel_sales_budget", "stock_group", "warehouse_stock_groups", "stock_group_name")),
    ("orphan_territory",      "excel_sales_budget",  "error", orphan("excel_sales_budget", "sales_territory",
                                                                     "(SELECT DISTINCT sales_territory FROM application_state_provinces)", "sales_territory")),

    ("quantity_not_positive",   "sales_order_lines",   "warning", rule("sales_order_lines", "quantity <= 0")),
    ("quantity_not_positive",   "sales_invoice_lines", "warning", rule("sales_invoice_lines", "quantity <= 0")),
    ("negative_unit_price",     "sales_invoice_lines", "warning", rule("sales_invoice_lines", "unit_price < 0")),
    ("outers_not_positive",     "purchasing_purchase_order_lines", "warning", rule("purchasing_purchase_order_lines", "ordered_outers <= 0")),
    ("negative_stock",          "warehouse_stock_item_holdings",   "warning", rule("warehouse_stock_item_holdings", "quantity_on_hand < 0")),
    ("negative_budget",         "excel_sales_budget",  "warning", rule("excel_sales_budget", "budget_amount < 0")),
    ("target_pct_out_of_range", "excel_supplier_contracts", "warning", rule("excel_supplier_contracts", "on_time_target_pct NOT BETWEEN 0 AND 1")),
    ("delivery_before_order",   "sales_orders",        "warning", rule("sales_orders", "expected_delivery_date < order_date")),
]

results = []
for check_name, table, severity, sql in checks:
    failed  = spark.sql(sql).collect()[0][0]
    checked = spark.read.table(table).count()
    status  = "pass" if failed == 0 else severity
    results.append((run_id, run_at, check_name, table, severity, checked, failed, status))

schema = ("run_id string, run_at timestamp, check_name string, table_name string, "
          "severity string, rows_checked long, rows_failed long, status string")
log = spark.createDataFrame(results, schema)
log.write.mode("append").saveAsTable("log_data_quality")

display(log.orderBy("status", "table_name"))

# Data quality gate: stop the pipeline if any error severity check failed in this run
failed_errors = log.filter("status = 'error'").select("check_name", "table_name", "rows_failed").collect()

if failed_errors:
    detail = "; ".join(f"{r.check_name} on {r.table_name} ({r.rows_failed} rows)" for r in failed_errors)
    raise Exception(f"DATA QUALITY GATE FAILED: {len(failed_errors)} error checks failed. {detail}")

warnings = log.filter("status = 'warning'").count()
print(f"Data quality gate passed. Errors: 0. Warnings: {warnings}. run_id {run_id}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# # nb_silver_data_quality
# Runs data quality checks on Silver and appends results to log_data_quality (ticket #13).
# Check types: duplicate keys (error), orphan references (error), impossible values and date logic (warning).
# One row per check per run. rows_failed = 0 means pass. Add a check with one line in `checks`.
