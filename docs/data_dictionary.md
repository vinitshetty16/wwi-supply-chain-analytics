# Data dictionary

Version 1.0, 7 December 2026. Ticket #3. Describes the Gold layer (`lh_gold`) and the semantic model `sm_supply_chain`.
Money is in USD. Financial year runs 1 November to 31 October and is named after the year it ends (1 Nov 2026 to 31 Oct 2027 is FY2027).

## Dimensions

### dim_date
One row per calendar day, from 1 January 2013 to 31 December 2027.

| Column | Type | Definition |
| --- | --- | --- |
| date_key | int | Date as a number, YYYYMMDD. Primary key. |
| date | date | Calendar date |
| day_name | string | Monday to Sunday |
| is_weekend | boolean | True on Saturday and Sunday |
| month_start_date | date | First day of the month |
| month_number | int | 1 for January through 12 for December. Sorts month names correctly in Power BI. |
| month_name | string | January to December |
| calendar_year | int | Calendar year |
| fiscal_year | int | WWI financial year, ending 31 October |
| fiscal_month_number | int | 1 for November through 12 for October |

### dim_stock_item
One row per stock item.

| Column | Type | Definition |
| --- | --- | --- |
| stock_item_key | int | Surrogate key. -1 is Unknown. |
| stock_item_id | int | StockItemID in the source system |
| stock_item_name | string | Product name |
| stock_group_key | int | Link to the item's primary stock group |
| supplier_name | string | Supplier who provides the item |
| color | string | Item colour, Unknown when not set |
| brand | string | Brand, Unknown when not set |
| lead_time_days | int | Days the supplier usually takes to deliver, as recorded on the item |
| quantity_per_outer | int | Units in one outer carton, used to convert purchase quantities |
| unit_price | decimal | Current selling price per unit |
| is_chiller_stock | boolean | True if the item must be kept cold |

### dim_stock_group
One row per stock group. Shared by stock items and the sales budget.

| Column | Type | Definition |
| --- | --- | --- |
| stock_group_key | int | Surrogate key. -1 is Unknown. |
| stock_group_name | string | Product category, for example Novelty Items or Toys |

### dim_customer
One row per customer.

| Column | Type | Definition |
| --- | --- | --- |
| customer_key | int | Surrogate key. -1 is Unknown. |
| customer_id | int | CustomerID in the source system |
| customer_name | string | Customer name |
| customer_category | string | Type of customer, for example Novelty Shop or Supermarket |
| buying_group | string | Buying group the customer belongs to, or None |
| delivery_city | string | City goods are delivered to |
| state_province | string | State or province of the delivery city |
| sales_territory_key | int | Link to the sales territory of the delivery city |
| country | string | Country of the delivery city |
| account_opened_date | date | Date the customer account was opened |

### dim_supplier
One row per supplier.

| Column | Type | Definition |
| --- | --- | --- |
| supplier_key | int | Surrogate key. -1 is Unknown. |
| supplier_id | int | SupplierID in the source system |
| supplier_name | string | Supplier name |
| supplier_category | string | Type of supplier |
| contract_lead_time_days | int | Lead time agreed in the supplier contract (Excel) |
| minimum_order_quantity | int | Minimum units per order agreed in the contract (Excel) |
| on_time_target_pct | decimal | Share of deliveries the supplier agreed to deliver on time (Excel) |

### dim_sales_territory
One row per sales territory.

| Column | Type | Definition |
| --- | --- | --- |
| sales_territory_key | int | Surrogate key. -1 is Unknown. |
| sales_territory | string | Territory name, for example Southeast or Plains |

## Facts

### fact_sales
One row per invoice line. Source of actual sales.

| Column | Type | Definition |
| --- | --- | --- |
| invoice_id | int | Invoice number in the source system |
| invoice_line_id | int | Invoice line number in the source system |
| invoice_date_key | int | Date the invoice was raised |
| customer_key | int | Customer invoiced |
| stock_item_key | int | Item sold |
| quantity | int | Units sold |
| unit_price | decimal | Price per unit before tax |
| tax_amount | decimal | Tax on the line |
| sales_amount | decimal | Line total including tax |
| sales_amount_ex_tax | decimal | Line total excluding tax |
| profit | decimal | Profit on the line as recorded by WWI |

### fact_order_lines
One row per customer order line. Used for open orders and backorders.

| Column | Type | Definition |
| --- | --- | --- |
| order_id | int | Order number in the source system |
| order_line_id | int | Order line number in the source system |
| order_date_key | int | Date the customer placed the order |
| expected_delivery_date_key | int | Date the customer expects delivery |
| customer_key | int | Customer who ordered |
| stock_item_key | int | Item ordered |
| quantity | int | Units ordered |
| picked_quantity | int | Units picked in the warehouse so far |
| open_quantity | int | Units still waiting to be picked |
| unit_price | decimal | Price per unit before tax |
| backorder_value | decimal | Open quantity times unit price |

### fact_purchases
One row per purchase order line.

| Column | Type | Definition |
| --- | --- | --- |
| purchase_order_id | int | Purchase order number in the source system |
| purchase_order_line_id | int | Purchase order line number in the source system |
| order_date_key | int | Date WWI placed the order |
| expected_delivery_date_key | int | Date the supplier was due to deliver |
| last_receipt_date_key | int | Date goods were last received for the line. -1 if nothing received yet. |
| supplier_key | int | Supplier ordered from |
| stock_item_key | int | Item ordered |
| ordered_outers | int | Outer cartons ordered |
| received_outers | int | Outer cartons received |
| ordered_units | int | Units ordered (outers times units per outer) |
| is_finalized | boolean | True when the line is closed in the source system |
| is_late | boolean | True when goods arrived after the expected delivery date |
| purchase_amount | decimal(18,2) | Ordered value of the line at expected price (USD) |
| lead_time_days | int | Days from order to last receipt; null if not yet received |

### fact_stock_snapshot
One row per stock item per day. Appended daily from the date the pipeline goes live.

| Column | Type | Definition |
| --- | --- | --- |
| snapshot_date_key | int | Day the snapshot was taken |
| stock_item_key | int | Item |
| quantity_on_hand | int | Units in the warehouse |
| reorder_level | int | Level at which WWI should reorder |
| target_stock_level | int | Level WWI aims to hold |
| last_cost_price | decimal | Most recent cost per unit |
| stock_value | decimal | Quantity on hand times last cost price |
| avg_daily_units_90d | decimal | Average units sold per day over the previous 90 days |
| days_of_cover | decimal | Days current stock would last at recent demand. Null when nothing sold in 90 days. |
| is_below_reorder | boolean | True when quantity on hand is under the reorder level |
| is_overstocked | boolean | True when quantity on hand is over the target level |

### fact_sales_budget
One row per month, stock group and sales territory. Loaded from the sales budget workbook.

| Column | Type | Definition |
| --- | --- | --- |
| month_date_key | int | First day of the budget month |
| stock_group_key | int | Stock group the budget applies to |
| sales_territory_key | int | Territory the budget applies to |
| budget_amount | decimal | Budgeted sales excluding tax |

## Measures (planned)

Written in full once built under ticket #16. Shown in the report in Title Case.

| Measure | Definition |
| --- | --- |
| Total Sales | Sum of sales excluding tax |
| Gross Profit | Sum of profit |
| Gross Margin % | Gross profit divided by total sales |
| Sales Budget | Sum of budget amount |
| Sales vs Budget | Total sales minus sales budget |
| Sales vs Budget % | Sales vs budget divided by sales budget |
| Backorder Value | Sum of backorder value on open order lines |
| Stock Value | Sum of stock value on the latest snapshot day |
| Days of Cover | Days of cover on the latest snapshot day |
| Items at Risk | Count of items under 14 days of cover on the latest snapshot day |
| Items Below Reorder Level | Count of items below their reorder level on the latest snapshot day |
| Overstock Value | Stock value above target level on the latest snapshot day |
| On Time Delivery % | Received purchase order lines that were not late, divided by all received lines |

## Measures (sm_supply_chain)

| Measure | Folder | Definition | Format |
|---|---|---|---|
| Total Sales | Sales | Sum of sales amount ex tax | Currency |
| Gross Profit | Sales | Sum of profit | Currency |
| Gross Margin % | Sales | Gross Profit / Total Sales | % 1 dp |
| Units Sold | Sales | Sum of quantity sold | Whole number |
| Sales Budget | Budget | Sum of budget; blank when filtered by item or customer (budget grain is territory and month) | Currency |
| Sales vs Budget | Budget | Total Sales minus Sales Budget | Currency |
| Sales vs Budget % | Budget | Sales vs Budget / Sales Budget | % 1 dp |
| Stock Value | Stock | Stock value on latest snapshot day | Currency |
| Items at Risk | Stock | Items under 14 days of cover on latest snapshot | Whole number |
| Items Below Reorder Level | Stock | Items below reorder level on latest snapshot | Whole number |
| Overstock Value | Stock | Value of stock above target level on latest snapshot | Currency |
| Days of Cover | Stock | Quantity on hand / average daily units (90 days) | Decimal 1 dp |
| Backorder Value | Orders | Sum of backorder value | Currency |
| Open Order Lines | Orders | Order lines with open quantity above 0 | Whole number |
| On Time Delivery % | Suppliers | Received lines not late / received lines, by receipt date | % 1 dp |
| Late Deliveries | Suppliers | Received lines after expected delivery date, by receipt date | Whole number |
| DQ Last Run | Data Quality | Latest data quality run time (UTC) | dd mmm yyyy hh:nn |
| DQ Checks Failed | Data Quality | Checks not passed in latest run; blank means zero | Whole number |
| Purchase Spend | Suppliers | Sum of ordered value at expected price | Currency |
| Purchase Lines | Suppliers | Count of purchase order lines | Whole number |
| Active Suppliers | Suppliers | Distinct suppliers with purchase lines (excludes Unknown) | Whole number |
| Avg Lead Time (Days) | Suppliers | Average days order to receipt, received lines only | Decimal 1 dp |
| Max Lead Time (Days) | Suppliers | Longest days order to receipt | Whole number |
| Top Supplier Share % | Suppliers | Largest single supplier's spend / total spend | % 1 dp |

Stock measures are semi additive. They use the latest snapshot day only and must never be summed across dates.
