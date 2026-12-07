# Naming conventions

All names are lowercase snake_case unless stated otherwise.

## Fabric workspaces
| Environment | Name |
| --- | --- |
| Development | wwi_supplychain_dev |
| Production | wwi_supplychain_prod |

## Fabric items
| Prefix | Item | Example |
| --- | --- | --- |
| lh_ | Lakehouse | lh_bronze, lh_silver, lh_gold |
| pl_ | Data pipeline | pl_ingest_sql_bronze, pl_orchestrate_daily |
| df_ | Dataflow Gen2 | df_ingest_excel_bronze |
| nb_ | Notebook | nb_bronze_to_silver_sales |
| sm_ | Semantic model | sm_supply_chain |
| rpt_ | Report | rpt_supply_chain |
| conn_ | Gateway connection | conn_wwi_sqlserver |

## Tables
| Layer | Pattern | Example |
| --- | --- | --- |
| Bronze | source schema + table | sales_orders, purchasing_suppliers |
| Silver | same as Bronze, cleaned | sales_orders |
| Gold | dim_ or fact_ + subject | dim_stock_item, fact_sales |
| Logs | log_ + subject | log_data_quality, log_watermark |

## Columns
- Source keys end in _id (order_id), surrogate keys in Gold end in _key (stock_item_key)
- Dates end in _date, timestamps in _at (order_date, loaded_at)
- True or false flags start with is_ (is_backordered)

## DAX measures
Title Case with spaces, grouped in display folders: Total Sales, Sales vs Budget %, Days of Cover

## Git
- Branches: type/issue-number-short-name, for example feature/9-sql-to-bronze
- Commits: type: summary (#issue), for example feat: load sql tables to bronze (#9)
- Types: feat (new feature), fix (bug fix), docs (documentation), refactor, test, chore (housekeeping)
