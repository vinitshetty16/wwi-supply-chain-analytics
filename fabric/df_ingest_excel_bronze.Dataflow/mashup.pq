[StagingDefinition = [Kind = "FastCopy"]]
section Section1;
[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "excel_supplier_contracts_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared excel_supplier_contracts = let
  Source = Excel.Workbook(File.Contents("C:\WWI_Share\supplier_contracts.xlsx"), null, true),
  #"Navigation 1" = Source{[Item = "contracts", Kind = "Sheet"]}[Data],
  #"Promoted headers" = Table.PromoteHeaders(#"Navigation 1", [PromoteAllScalars = true]),
  #"Changed column type" = Table.TransformColumnTypes(#"Promoted headers", {{"supplier_id", Int64.Type}, {"supplier_name", type text}, {"contract_lead_time_days", Int64.Type}, {"minimum_order_quantity", Int64.Type}, {"on_time_target_pct", type number}, {"contract_start_date", type date}, {"contract_end_date", type date}}),
  #"Added custom" = Table.AddColumn(#"Changed column type", "loaded_at", each DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
  #"Changed column type 1" = Table.TransformColumnTypes(#"Added custom", {{"loaded_at", type datetime}}),
  #"Added custom 1" = Table.AddColumn(#"Changed column type 1", "source_system", each "excel_share"),
  #"Changed column type 2" = Table.TransformColumnTypes(#"Added custom 1", {{"source_system", type text}}),
  #"Removed blank rows" = Table.SelectRows(#"Changed column type 2", each not List.IsEmpty(List.RemoveMatchingItems(Record.FieldValues(_), {"", null})))
in
  #"Removed blank rows";
shared excel_supplier_contracts_DataDestination = let
  Pattern = Lakehouse.Contents([HierarchicalNavigation = true, EnableVorder = true, OutputMetadataRefresh = true, CreateNavigationProperties = false, EnableFolding = false]),
  Navigation_1 = Pattern{[workspaceId = "ea2995f4-dc7a-45a3-af2d-dec430fe9342"]}[Data],
  Navigation_2 = Navigation_1{[lakehouseId = "970af17e-af4f-4ac5-a641-39e630537f00"]}[Data],
  Navigation_3 = Navigation_2{[Id = "dbo", ItemKind = "Schema"]}[Data],
  TableNavigation = Navigation_3{[Id = "excel_supplier_contracts", ItemKind = "Table"]}?[Data]?
in
  TableNavigation;
[DataDestinations = {[Definition = [Kind = "Reference", QueryName = "excel_sales_budget_DataDestination", IsNewTarget = true], Settings = [Kind = "Automatic", TypeSettings = [Kind = "Table"]]]}]
shared excel_sales_budget = let
  Source = Excel.Workbook(File.Contents("C:\WWI_Share\sales_budget.xlsx"), null, true),
  #"Navigation 1" = Source{[Item = "budget", Kind = "Sheet"]}[Data],
  #"Promoted headers" = Table.PromoteHeaders(#"Navigation 1", [PromoteAllScalars = true]),
  #"Changed column type" = Table.TransformColumnTypes(#"Promoted headers", {{"budget_month", type date}, {"stock_group", type text}, {"sales_territory", type text}, {"budget_amount", Int64.Type}}),
  #"Changed column type 1" = Table.TransformColumnTypes(#"Changed column type", {{"budget_amount", type number}}),
  #"Added custom" = Table.AddColumn(#"Changed column type 1", "loaded_at", each DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
  #"Changed column type 2" = Table.TransformColumnTypes(#"Added custom", {{"loaded_at", type datetime}}),
  #"Added custom 1" = Table.AddColumn(#"Changed column type 2", "source_system", each "excel_share"),
  #"Changed column type 3" = Table.TransformColumnTypes(#"Added custom 1", {{"source_system", type text}})
in
  #"Changed column type 3";
shared excel_sales_budget_DataDestination = let
  Pattern = Lakehouse.Contents([HierarchicalNavigation = true, EnableVorder = true, OutputMetadataRefresh = true, CreateNavigationProperties = false, EnableFolding = false]),
  Navigation_1 = Pattern{[workspaceId = "ea2995f4-dc7a-45a3-af2d-dec430fe9342"]}[Data],
  Navigation_2 = Navigation_1{[lakehouseId = "970af17e-af4f-4ac5-a641-39e630537f00"]}[Data],
  Navigation_3 = Navigation_2{[Id = "dbo", ItemKind = "Schema"]}[Data],
  TableNavigation = Navigation_3{[Id = "excel_sales_budget", ItemKind = "Table"]}?[Data]?
in
  TableNavigation;
