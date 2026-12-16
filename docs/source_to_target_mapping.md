# Source to target mapping

Version 1.0, 7 December 2026. Ticket #4. Requirements FR-01 to FR-04, FR-06, FR-08.

## 1. General rules

| Layer | Rule |
| --- | --- |
| Bronze | Copy each source table as is. Add `loaded_at` (load timestamp) and `source_system`. No other changes. |
| Silver | Rename columns from PascalCase to snake_case (`StockItemID` becomes `stock_item_id`). Set data types. Trim text. Remove duplicates on the primary key, keeping the row with the latest `last_edited_when`. Send rows that fail checks to a quarantine table with a reason. |
| Gold | Build facts and dimensions. Add surrogate keys ending in `_key`. Replace source IDs in facts with surrogate keys. Unknown members use key -1. |

## 2. Table level mapping, in scope

Row counts are from the source profile on 7 December 2026, taken during data generation, so they will grow.

| Source table | Rows | Load type | Change column | Silver table | Feeds Gold |
| --- | --- | --- | --- | --- | --- |
| Sales.Orders | 155,500 | Incremental | LastEditedWhen | sales_orders | fact_order_lines |
| Sales.OrderLines | 485,395 | Incremental | LastEditedWhen | sales_order_lines | fact_order_lines |
| Sales.Invoices | 148,307 | Incremental | LastEditedWhen | sales_invoices | fact_sales |
| Sales.InvoiceLines | 478,046 | Incremental | LastEditedWhen | sales_invoice_lines | fact_sales |
| Sales.Customers | 718 | Full | (temporal) | sales_customers | dim_customer |
| Sales.CustomerCategories | 8 | Full | (temporal) | sales_customer_categories | dim_customer |
| Sales.BuyingGroups | 2 | Full | (temporal) | sales_buying_groups | dim_customer |
| Purchasing.PurchaseOrders | 4,131 | Incremental | LastEditedWhen | purchasing_purchase_orders | fact_purchases |
| Purchasing.PurchaseOrderLines | 17,417 | Incremental | LastEditedWhen | purchasing_purchase_order_lines | fact_purchases |
| Purchasing.Suppliers | 13 | Full | (temporal) | purchasing_suppliers | dim_supplier |
| Purchasing.SupplierCategories | 9 | Full | (temporal) | purchasing_supplier_categories | dim_supplier |
| Warehouse.StockItems | 227 | Full | (temporal) | warehouse_stock_items | dim_stock_item |
| Warehouse.StockItemHoldings | 227 | Full | LastEditedWhen | warehouse_stock_item_holdings | fact_stock_snapshot |
| Warehouse.StockGroups | 10 | Full | (temporal) | warehouse_stock_groups | dim_stock_item |
| Warehouse.StockItemStockGroups | 442 | Full | LastEditedWhen | warehouse_stock_item_stock_groups | dim_stock_item |
| Warehouse.Colors | 36 | Full | (temporal) | warehouse_colors | dim_stock_item |
| Warehouse.PackageTypes | 14 | Full | (temporal) | warehouse_package_types | dim_stock_item |
| Application.Cities | 37,940 | Full | (temporal) | application_cities | dim_customer |
| Application.StateProvinces | 53 | Full | (temporal) | application_state_provinces | dim_customer, dim_sales_territory |
| Application.Countries | 190 | Full | (temporal) | application_countries | dim_customer |
| Excel: supplier contracts | 13 | Full | none | excel_supplier_contracts | dim_supplier |
| Excel: sales budget | about 3,000 | Full | none | excel_sales_budget | fact_sales_budget |

StockItemHoldings is loaded in full every day even though it has LastEditedWhen, because the daily snapshot needs every item, changed or not.

## 3. Out of scope

| Source table | Reason |
| --- | --- |
| All `_Archive` tables | Row history for temporal tables, not needed for reporting |
| Warehouse.ColdRoomTemperatures, VehicleTemperatures | Simulated sensor data, not part of the business questions |
| Sales.CustomerTransactions, Purchasing.SupplierTransactions | Finance ledger data, out of scope in the brief |
| Warehouse.StockItemTransactions | Stock movement detail, candidate for phase 2 |
| Sales.SpecialDeals, Application.People, PaymentMethods, TransactionTypes, DeliveryMethods, SystemParameters | Not needed to answer the five business questions |

## 4. Gold model

| Gold table | Grain (one row per) | Built from | Answers question |
| --- | --- | --- | --- |
| dim_date | Calendar day | Generated, financial year starts 1 November | All |
| dim_stock_item | Stock item | StockItems, StockGroups, StockItemStockGroups, Colors, PackageTypes | 1, 4, 5 |
| dim_stock_group | Stock group | StockGroups | 4 |
| dim_customer | Customer | Customers, CustomerCategories, BuyingGroups, Cities, StateProvinces, Countries | 3, 4 |
| dim_supplier | Supplier | Suppliers, SupplierCategories, supplier contracts workbook | 2 |
| dim_sales_territory | Sales territory | Distinct StateProvinces.SalesTerritory | 4 |
| fact_sales | Invoice line | InvoiceLines joined to Invoices | 1, 4 |
| fact_order_lines | Order line | OrderLines joined to Orders | 3 |
| fact_purchases | Purchase order line | PurchaseOrderLines joined to PurchaseOrders | 2 |
| fact_purchases | purchase_amount | Purchasing.PurchaseOrderLines | OrderedOuters × ExpectedUnitPricePerOuter, decimal(18,2) |
| fact_purchases | lead_time_days | Purchasing.PurchaseOrders, PurchaseOrderLines | DATEDIFF(day, OrderDate, LastReceiptDate); null when not received |
| fact_stock_snapshot | Stock item per day | StockItemHoldings, appended daily | 1, 5 |
| fact_sales_budget | Month, stock group, territory | Sales budget workbook | 4 |

## 5. Column rules for derived fields

| Gold column | Rule |
| --- | --- |
| fact_sales.sales_amount | `extended_price` from InvoiceLines (quantity times unit price plus tax) |
| fact_sales.sales_amount_ex_tax | `extended_price - tax_amount` |
| fact_sales.profit | `line_profit` from InvoiceLines |
| fact_order_lines.open_quantity | `quantity - picked_quantity` where `picking_completed_when` is null, else 0 |
| fact_order_lines.backorder_value | `open_quantity * unit_price` |
| fact_purchases.ordered_units | `ordered_outers * quantity_per_outer` from StockItems |
| fact_purchases.is_late | 1 when the last receipt date is after `expected_delivery_date` on the purchase order (brief decision, 7 December 2026) |
| fact_stock_snapshot.days_of_cover | `quantity_on_hand` divided by average daily units sold over the last 90 days. Null when nothing sold. |
| fact_stock_snapshot.is_below_reorder | 1 when `quantity_on_hand < reorder_level` |
| fact_stock_snapshot.is_overstocked | 1 when `quantity_on_hand > target_stock_level` |
| dim_stock_item.primary_stock_group | Items can belong to several stock groups. Use the group with the lowest StockGroupID as the primary one, so budget and sales join on one group per item. |
| dim_customer.sales_territory | `SalesTerritory` from StateProvinces, through the customer's delivery city |

## 6. Rules to confirm during build

- Confirm `open_quantity` matches how WWI marks backorders, by checking a sample of orders where `BackorderOrderID` is set.
- Confirm the primary stock group rule gives sensible budget totals.
