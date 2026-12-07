-- The built-in display of a board, when the SDK supports it.
-- Parameters:
--   :board_uid  the board of the configuration
--   :sdk_uid    the SDK of the configuration
SELECT
    *, uid AS item_uid, (name) AS item_title
FROM
    Displays
WHERE
    Displays.uid == (
        SELECT
            Boards.display
        FROM
            Boards
        WHERE
            Boards.uid == :board_uid
    )
    AND (
        Displays.uid IN (
            SELECT
                SDKToDisplay.display_uid
            FROM
                SDKToDisplay
            WHERE
                SDKToDisplay.sdk_uid == :sdk_uid
        )
    )
ORDER BY CASE WHEN Displays.uid = "NO_DISPLAY" THEN 1 ELSE 2 END, name DESC
