# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "14327e49-f7c7-495a-bff8-da5d10033866",
# META       "default_lakehouse_name": "lh_gold",
# META       "default_lakehouse_workspace_id": "ea2995f4-dc7a-45a3-af2d-dec430fe9342",
# META       "known_lakehouses": [
# META         {
# META           "id": "14327e49-f7c7-495a-bff8-da5d10033866"
# META         },
# META         {
# META           "id": "52fa3f95-17ff-4876-83a8-702c3f353794"
# META         }
# META       ]
# META     }
# META   }
# META }

# CELL ********************

from pyspark.sql import functions as F

SILVER = "lh_silver.dbo"

dates = spark.sql("""
    SELECT explode(sequence(to_date('2013-01-01'), to_date('2027-12-31'), interval 1 day)) AS date
""")

dim_date = dates.select(
    F.date_format("date", "yyyyMMdd").cast("int").alias("date_key"),
    F.col("date"),
    F.date_format("date", "EEEE").alias("day_name"),
    F.dayofweek("date").isin(1, 7).alias("is_weekend"),
    F.trunc("date", "month").alias("month_start_date"),
    F.month("date").alias("month_number"),
    F.date_format("date", "MMMM").alias("month_name"),
    F.year("date").alias("calendar_year"),
    F.when(F.month("date") >= 11, F.year("date") + 1).otherwise(F.year("date")).alias("fiscal_year"),
    ((F.month("date") + 1) % 12 + 1).alias("fiscal_month_number"),
)

unknown_date = spark.createDataFrame(
    [(-1, None, "Unknown", False, None, 0, "Unknown", 0, 0, 0)],
    "date_key int, date date, day_name string, is_weekend boolean, month_start_date date, "
    "month_number int, month_name string, calendar_year int, fiscal_year int, fiscal_month_number int")

dim_date = dim_date.unionByName(unknown_date)
dim_date.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable("dim_date")

print("Rows:", spark.read.table("dim_date").count())
display(spark.read.table("dim_date")
        .filter(F.col("date").isin("2026-10-31", "2026-11-01", "2026-12-25")))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

from pyspark.sql.window import Window
from pyspark.sql.types import StructType, StructField

def s(table):
    return spark.read.table(f"{SILVER}.{table}")

def add_key(df, key_name, order_col):
    cols = list(df.columns)
    return df.withColumn(key_name, F.row_number().over(Window.orderBy(order_col))).select(key_name, *cols)

def with_unknown(df, key_name):
    fields = [StructField(f.name, f.dataType, True) for f in df.schema.fields]
    values = tuple(-1 if f.name == key_name
                   else ("Unknown" if f.dataType.simpleString() == "string" else None)
                   for f in df.schema.fields)
    return df.unionByName(spark.createDataFrame([values], StructType(fields)))

def save(df, name):
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)
    print(f"{name}: {spark.read.table(name).count()} rows")

# 1. dim_stock_group
sg = s("warehouse_stock_groups").select("stock_group_id", "stock_group_name")
save(with_unknown(add_key(sg, "stock_group_key", "stock_group_id"), "stock_group_key"), "dim_stock_group")

# 2. dim_sales_territory
terr = s("application_state_provinces").select("sales_territory").distinct()
save(with_unknown(add_key(terr, "sales_territory_key", "sales_territory"), "sales_territory_key"), "dim_sales_territory")

# 3. dim_stock_item (primary stock group = lowest StockGroupID, per the mapping)
primary_group = (s("warehouse_stock_item_stock_groups")
                 .groupBy("stock_item_id").agg(F.min("stock_group_id").alias("stock_group_id")))
items = (s("warehouse_stock_items")
         .join(primary_group, "stock_item_id", "left")
         .join(spark.read.table("dim_stock_group").select("stock_group_id", "stock_group_key"), "stock_group_id", "left")
         .join(s("purchasing_suppliers").select("supplier_id", "supplier_name"), "supplier_id", "left")
         .join(s("warehouse_colors").select("color_id", "color_name"), "color_id", "left")
         .select("stock_item_id", "stock_item_name",
                 F.coalesce("stock_group_key", F.lit(-1)).alias("stock_group_key"),
                 "supplier_name",
                 F.coalesce("color_name", F.lit("Unknown")).alias("color"),
                 F.coalesce("brand", F.lit("Unknown")).alias("brand"),
                 "lead_time_days", "quantity_per_outer", "unit_price", "is_chiller_stock"))
save(with_unknown(add_key(items, "stock_item_key", "stock_item_id"), "stock_item_key"), "dim_stock_item")

# 4. dim_customer
cust = (s("sales_customers")
        .join(s("sales_customer_categories").select("customer_category_id", "customer_category_name"), "customer_category_id", "left")
        .join(s("sales_buying_groups").select("buying_group_id", "buying_group_name"), "buying_group_id", "left")
        .join(s("application_cities").select(F.col("city_id").alias("delivery_city_id"), "city_name", "state_province_id"), "delivery_city_id", "left")
        .join(s("application_state_provinces").select("state_province_id", "state_province_name", "sales_territory", "country_id"), "state_province_id", "left")
        .join(s("application_countries").select("country_id", "country_name"), "country_id", "left")
        .join(spark.read.table("dim_sales_territory").select("sales_territory", "sales_territory_key"), "sales_territory", "left")
        .select("customer_id", "customer_name",
                F.coalesce("customer_category_name", F.lit("Unknown")).alias("customer_category"),
                F.coalesce("buying_group_name", F.lit("None")).alias("buying_group"),
                F.col("city_name").alias("delivery_city"),
                F.col("state_province_name").alias("state_province"),
                F.coalesce("sales_territory_key", F.lit(-1)).alias("sales_territory_key"),
                F.col("country_name").alias("country"),
                "account_opened_date"))
save(with_unknown(add_key(cust, "customer_key", "customer_id"), "customer_key"), "dim_customer")

# 5. dim_supplier (SQL Server + the Excel contracts)
sup = (s("purchasing_suppliers")
       .join(s("purchasing_supplier_categories").select("supplier_category_id", "supplier_category_name"), "supplier_category_id", "left")
       .join(s("excel_supplier_contracts").select("supplier_id", "contract_lead_time_days", "minimum_order_quantity", "on_time_target_pct"), "supplier_id", "left")
       .select("supplier_id", "supplier_name",
               F.coalesce("supplier_category_name", F.lit("Unknown")).alias("supplier_category"),
               "contract_lead_time_days", "minimum_order_quantity", "on_time_target_pct"))
save(with_unknown(add_key(sup, "supplier_key", "supplier_id"), "supplier_key"), "dim_supplier")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

def keys(dim, id_col, key_col):
    return spark.read.table(dim).filter(F.col(key_col) != -1).select(id_col, key_col)

def date_key(col):
    return F.coalesce(F.date_format(col, "yyyyMMdd").cast("int"), F.lit(-1))

def k(col):
    return F.coalesce(F.col(col), F.lit(-1)).alias(col)

cust_keys = keys("dim_customer", "customer_id", "customer_key")
item_keys = (spark.read.table("dim_stock_item").filter("stock_item_key != -1")
             .select("stock_item_id", "stock_item_key", "quantity_per_outer"))
sup_keys  = keys("dim_supplier", "supplier_id", "supplier_key")

# fact_sales: one row per invoice line
fact_sales = (s("sales_invoice_lines")
    .join(s("sales_invoices").select("invoice_id", "customer_id", "invoice_date"), "invoice_id", "left")
    .join(cust_keys, "customer_id", "left")
    .join(item_keys, "stock_item_id", "left")
    .select("invoice_id", "invoice_line_id",
            date_key("invoice_date").alias("invoice_date_key"),
            k("customer_key"), k("stock_item_key"),
            "quantity", "unit_price", "tax_amount",
            F.col("extended_price").alias("sales_amount"),
            (F.col("extended_price") - F.col("tax_amount")).alias("sales_amount_ex_tax"),
            F.col("line_profit").alias("profit")))
save(fact_sales, "fact_sales")

# fact_order_lines: one row per order line
open_qty = F.when(F.col("picking_completed_when").isNull(),
                  F.col("quantity") - F.col("picked_quantity")).otherwise(F.lit(0))
fact_order_lines = (s("sales_order_lines")
    .join(s("sales_orders").select("order_id", "customer_id", "order_date", "expected_delivery_date"), "order_id", "left")
    .join(cust_keys, "customer_id", "left")
    .join(item_keys, "stock_item_id", "left")
    .select("order_id", "order_line_id",
            date_key("order_date").alias("order_date_key"),
            date_key("expected_delivery_date").alias("expected_delivery_date_key"),
            k("customer_key"), k("stock_item_key"),
            "quantity", "picked_quantity",
            open_qty.alias("open_quantity"),
            "unit_price",
            (open_qty * F.col("unit_price")).alias("backorder_value")))
save(fact_order_lines, "fact_order_lines")

# fact_purchases: one row per purchase order line
fact_purchases = (s("purchasing_purchase_order_lines")
    .join(s("purchasing_purchase_orders").select("purchase_order_id", "supplier_id", "order_date", "expected_delivery_date"), "purchase_order_id", "left")
    .join(sup_keys, "supplier_id", "left")
    .join(item_keys, "stock_item_id", "left")
    .select("purchase_order_id", "purchase_order_line_id",
            date_key("order_date").alias("order_date_key"),
            date_key("expected_delivery_date").alias("expected_delivery_date_key"),
            date_key("last_receipt_date").alias("last_receipt_date_key"),
            k("supplier_key"), k("stock_item_key"),
            "ordered_outers", "received_outers",
            (F.col("ordered_outers") * F.col("quantity_per_outer")).alias("ordered_units"),
            (F.col("ordered_outers") * F.col("expected_unit_price_per_outer")).cast("decimal(18,2)").alias("purchase_amount"),  # new
            F.datediff("last_receipt_date", "order_date").alias("lead_time_days"),  # new
            F.col("is_order_line_finalized").alias("is_finalized"),
            F.when(F.col("last_receipt_date").isNotNull(),
                   F.col("last_receipt_date") > F.col("expected_delivery_date")).alias("is_late")))
save(fact_purchases, "fact_purchases")

# fact_sales_budget: one row per month, stock group, territory
fact_sales_budget = (s("excel_sales_budget")
    .join(spark.read.table("dim_stock_group").select(F.col("stock_group_name").alias("stock_group"), "stock_group_key"), "stock_group", "left")
    .join(spark.read.table("dim_sales_territory").select("sales_territory", "sales_territory_key"), "sales_territory", "left")
    .select(date_key("budget_month").alias("month_date_key"),
            k("stock_group_key"), k("sales_territory_key"),
            "budget_amount"))
save(fact_sales_budget, "fact_sales_budget")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# # nb_silver_to_gold
# Builds the Gold star schema in lh_gold from lh_silver (ticket #14).
# Order: dim_date, then dimensions (surrogate keys, Unknown = -1), then facts (key lookups, derived fields from the mapping).
# Full rebuild each run. Row counts of each fact must equal its Silver source.

# CELL ********************

from datetime import datetime
from zoneinfo import ZoneInfo

snapshot_date = datetime.now(ZoneInfo("Australia/Melbourne")).date()
snapshot_key = int(snapshot_date.strftime("%Y%m%d"))

# Average daily units sold per item over the 90 days up to the snapshot date
demand = spark.sql(f"""
    SELECT f.stock_item_key, SUM(f.quantity) / 90.0 AS avg_daily_units_90d
    FROM fact_sales f
    JOIN dim_date d ON f.invoice_date_key = d.date_key
    WHERE d.date > date_sub(DATE'{snapshot_date}', 90) AND d.date <= DATE'{snapshot_date}'
    GROUP BY f.stock_item_key
""")

snapshot = (s("warehouse_stock_item_holdings")
    .join(item_keys.select("stock_item_id", "stock_item_key"), "stock_item_id", "left")
    .join(demand, "stock_item_key", "left")
    .select(F.lit(snapshot_key).alias("snapshot_date_key"),
            F.coalesce("stock_item_key", F.lit(-1)).alias("stock_item_key"),
            "quantity_on_hand", "reorder_level", "target_stock_level", "last_cost_price",
            (F.col("quantity_on_hand") * F.col("last_cost_price")).alias("stock_value"),
            F.coalesce("avg_daily_units_90d", F.lit(0)).alias("avg_daily_units_90d"),
            F.when(F.col("avg_daily_units_90d") > 0,
                   F.col("quantity_on_hand") / F.col("avg_daily_units_90d")).alias("days_of_cover"),
            (F.col("quantity_on_hand") < F.col("reorder_level")).alias("is_below_reorder"),
            (F.col("quantity_on_hand") > F.col("target_stock_level")).alias("is_overstocked")))

# Replace only today's rows, so re-running the same day never duplicates
if spark.catalog.tableExists("fact_stock_snapshot"):
    (snapshot.write.mode("overwrite")
        .option("replaceWhere", f"snapshot_date_key = {snapshot_key}")
        .saveAsTable("fact_stock_snapshot"))
else:
    snapshot.write.mode("overwrite").saveAsTable("fact_stock_snapshot")

display(spark.sql("""
    SELECT snapshot_date_key,
           COUNT(*) AS items,
           SUM(CASE WHEN is_below_reorder THEN 1 ELSE 0 END) AS below_reorder,
           SUM(CASE WHEN days_of_cover < 14 THEN 1 ELSE 0 END) AS at_risk_under_14_days,
           SUM(CASE WHEN is_overstocked THEN 1 ELSE 0 END) AS overstocked,
           ROUND(SUM(stock_value), 2) AS total_stock_value
    FROM fact_stock_snapshot
    GROUP BY snapshot_date_key
"""))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
