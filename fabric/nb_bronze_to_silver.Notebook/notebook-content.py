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
# META         },
# META         {
# META           "id": "970af17e-af4f-4ac5-a641-39e630537f00"
# META         }
# META       ]
# META     }
# META   }
# META }

# CELL ********************

from pyspark.sql import functions as F

BRONZE = "lh_bronze.dbo" 

orders = spark.read.table(f"{BRONZE}.sales_orders")

print("Rows in Bronze:", orders.count())
print("Distinct OrderIDs:", orders.select("OrderID").distinct().count())

orders.printSchema()

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import re
from functools import reduce
from pyspark.sql.window import Window

def to_snake(name):
    """OrderID -> order_id, IsoAlpha3Code -> iso_alpha3_code, loaded_at stays loaded_at"""
    s = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', name)
    s = re.sub(r'(?<=[A-Z])(?=[A-Z][a-z])', '_', s)
    return s.lower()

def clean_to_silver(table, keys, order_col):
    df = spark.read.table(f"{BRONZE}.{table}")
    bronze_rows = df.count()

    # 1. Standardise column names to snake_case
    df = df.toDF(*[to_snake(c) for c in df.columns])
    keys = [to_snake(k) for k in keys]
    order_col = to_snake(order_col)

    # 2. Trim text and turn empty strings into proper nulls
    for col_name, col_type in df.dtypes:
        if col_type == "string":
            trimmed = F.trim(F.col(col_name))
            df = df.withColumn(col_name, F.when(trimmed == "", None).otherwise(trimmed))

    # 3. Quarantine rows with a missing key
    missing_key = reduce(lambda a, b: a | b, [F.col(k).isNull() for k in keys])
    bad = (df.filter(missing_key)
             .withColumn("quarantine_reason", F.lit("missing key"))
             .withColumn("quarantined_at", F.current_timestamp()))
    good = df.filter(~missing_key)

    # 4. Keep only the latest version of each key
    latest_first = Window.partitionBy(*keys).orderBy(F.col(order_col).desc(), F.col("loaded_at").desc())
    good = (good.withColumn("_rn", F.row_number().over(latest_first))
                .filter(F.col("_rn") == 1)
                .drop("_rn")
                .withColumn("silver_processed_at", F.current_timestamp()))

    # 5. Write to Silver (default lakehouse), quarantine separately
    good.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    quarantined = bad.count()
    if quarantined > 0:
        bad.write.mode("append").option("mergeSchema", "true").saveAsTable(f"quarantine_{table}")

    silver_rows = spark.read.table(table).count()
    return {"table": table, "bronze_rows": bronze_rows,
            "quarantined": quarantined, "silver_rows": silver_rows}

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

result = clean_to_silver("sales_orders", keys=["OrderID"], order_col="LastEditedWhen")
print(result)
display(spark.read.table("sales_orders").limit(5))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

silver_config = [
    # (bronze table, key columns, order column)
    ("sales_orders",                      ["OrderID"],             "LastEditedWhen"),
    ("sales_order_lines",                 ["OrderLineID"],         "LastEditedWhen"),
    ("sales_invoices",                    ["InvoiceID"],           "LastEditedWhen"),
    ("sales_invoice_lines",               ["InvoiceLineID"],       "LastEditedWhen"),
    ("sales_customers",                   ["CustomerID"],          "ValidFrom"),
    ("sales_customer_categories",         ["CustomerCategoryID"],  "ValidFrom"),
    ("sales_buying_groups",               ["BuyingGroupID"],       "ValidFrom"),
    ("purchasing_purchase_orders",        ["PurchaseOrderID"],     "LastEditedWhen"),
    ("purchasing_purchase_order_lines",   ["PurchaseOrderLineID"], "LastEditedWhen"),
    ("purchasing_suppliers",              ["SupplierID"],          "ValidFrom"),
    ("purchasing_supplier_categories",    ["SupplierCategoryID"],  "ValidFrom"),
    ("warehouse_stock_items",             ["StockItemID"],         "ValidFrom"),
    ("warehouse_stock_item_holdings",     ["StockItemID"],         "LastEditedWhen"),
    ("warehouse_stock_groups",            ["StockGroupID"],        "ValidFrom"),
    ("warehouse_stock_item_stock_groups", ["StockItemStockGroupID"], "LastEditedWhen"),
    ("warehouse_colors",                  ["ColorID"],             "ValidFrom"),
    ("warehouse_package_types",           ["PackageTypeID"],       "ValidFrom"),
    ("application_cities",                ["CityID"],              "ValidFrom"),
    ("application_state_provinces",       ["StateProvinceID"],     "ValidFrom"),
    ("application_countries",             ["CountryID"],           "ValidFrom"),
    ("excel_supplier_contracts",          ["supplier_id"],         "loaded_at"),
    ("excel_sales_budget",                ["budget_month", "stock_group", "sales_territory"], "loaded_at"),
]

results = [clean_to_silver(t, k, o) for t, k, o in silver_config]
display(spark.createDataFrame(results))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# # nb_bronze_to_silver
# Cleans every Bronze table into Silver (ticket #12).
# Steps per table: snake_case names, trim text and blanks to null, quarantine missing keys,
# keep latest version per key, overwrite Silver table.
# Tables and keys are defined in `silver_config`.
