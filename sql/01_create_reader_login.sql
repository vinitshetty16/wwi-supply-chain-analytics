-- Ticket #6: read-only login used by the on-premises data gateway (NFR-05)
-- Run as a sysadmin on the source SQL Server.

USE master;
CREATE LOGIN svc_fabric_reader
    WITH PASSWORD = '<YOUR_STRONG_PASSWORD>', CHECK_POLICY = ON;

USE WideWorldImporters;
CREATE USER svc_fabric_reader FOR LOGIN svc_fabric_reader;
ALTER ROLE db_datareader ADD MEMBER svc_fabric_reader;


-- Bug #29: row-level security on Sales.Customers hides all rows from users
-- who are not in a "<Territory> Sales" role. Add the reader to every territory role.
USE WideWorldImporters;
DECLARE @sql nvarchar(max) = N'';
SELECT @sql += N'ALTER ROLE ' + QUOTENAME(name) + N' ADD MEMBER svc_fabric_reader;' + CHAR(10)
FROM sys.database_principals
WHERE type = 'R' AND name LIKE N'% Sales';
PRINT @sql;
EXEC sys.sp_executesql @sql;
