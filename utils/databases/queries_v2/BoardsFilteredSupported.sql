-- Boards listing with optional filters applied before an MCU is selected, gated to supported (released) boards.
-- Parameters:
--   :search            search text, raw ('' = all)
--   :vendors           JSON array of vendors ('[]' = no vendor filter)
--   :categories        JSON array of categories ('[]' = no category filter)
--   :display_sockets   JSON array of display sockets ('[]' = no display socket filter)
--   :mikrobus_filter   1 = apply the mikroBUS count range, 0 = skip
--   :mikrobus_min      mikroBUS count minimum
--   :mikrobus_max      mikroBUS count maximum
--   :supported_boards  JSON array of supported (released) board names ('[]' = no gating)
--   :board_uid         the board of the configuration; listed first when it is a custom board ('' = none)
SELECT
    Boards.*,
    Boards.uid AS item_uid,
    Boards.name AS item_title
FROM Boards
WHERE
(
    Boards.uid NOT LIKE '%%generic%%'
    AND (Boards.name LIKE '%' || :search || '%'
    OR Boards.uid LIKE '%' || :search || '%'
    OR Boards.category LIKE '%' || :search || '%'
    OR Boards.default_device LIKE '%' || :search || '%'
    OR Boards.soldered_device LIKE '%' || :search || '%'
    OR Boards.vendor LIKE '%' || :search || '%')
)
-- Each list filter: an empty JSON array skips it.
AND (IFNULL(json_array_length(:vendors), 0) = 0 OR Boards.vendor IN (SELECT value FROM json_each(:vendors)))
AND (IFNULL(json_array_length(:categories), 0) = 0 OR Boards.category IN (SELECT value FROM json_each(:categories)))
AND (IFNULL(json_array_length(:display_sockets), 0) = 0 OR Boards.display_socket IN (SELECT value FROM json_each(:display_sockets)))
AND (
    CAST(:mikrobus_filter AS INTEGER) = 0
    OR COALESCE(Boards.mikrobus_count, 0) BETWEEN CAST(:mikrobus_min AS INTEGER) AND CAST(:mikrobus_max AS INTEGER)
)
-- Supported-boards filter: an empty :supported_boards skips it.
-- Generic/custom boards are structural fallbacks, not released products, so they are always exempt.
AND (
    IFNULL(json_array_length(:supported_boards), 0) = 0
    OR Boards.uid LIKE 'GENERIC_%'
    OR Boards.uid LIKE 'CUSTOM_BOARD_%'
    OR Boards.name IN (SELECT value FROM json_each(:supported_boards))
)
ORDER BY
    CASE
        WHEN Boards.uid = :board_uid AND Boards.uid LIKE 'CUSTOM_BOARD_%%' THEN 1
        WHEN Boards.uid LIKE 'CUSTOM_BOARD_%%' THEN 2
        WHEN Boards.uid LIKE '%%generic%%' THEN 3
        ELSE 4
    END,
    Boards.sort_order DESC,
    Boards.name;
