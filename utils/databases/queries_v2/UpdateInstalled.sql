-- Marks a row of a table as installed.
-- Parameters:
--   {table}  the table name
--   :uid     the row uid
UPDATE "{table}"
SET installed = True
WHERE uid = :uid
