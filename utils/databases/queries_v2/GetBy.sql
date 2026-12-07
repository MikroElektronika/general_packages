-- The rows of a table whose column has a value.
-- Parameters:
--   {table}   the table name
--   {column}  the column name
--   :value    the value
SELECT
    *
FROM
    "{table}"
WHERE
    "{column}" == :value
