-- Marks every row of a table as not installed.
-- Parameters:
--   {table}  the table name
UPDATE "{table}"
SET installed = False
