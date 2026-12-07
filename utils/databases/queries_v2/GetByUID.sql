-- One row of a table, by uid.
-- Parameters:
--   {table}  the table name
--   :uid     the row uid
SELECT
    *
FROM
    "{table}"
WHERE
    uid == :uid
