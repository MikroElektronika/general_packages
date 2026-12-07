-- Displays for a board display socket and mikroBUS slots.
-- Parameters:
--   :search       search text, raw ('' = all)
--   :socket_type  display socket type of the board (Boards.display_socket)
--   :sdk_uid      the SDK of the configuration
--   :device_uid   the MCU of the configuration; socket displays need an MCU with a TFT socket
--   :board_uid    the board of the configuration
-- mikroBUS displays (Displays.display_socket = 'MIKROBUS_SOCKET') are offered for every
-- board with at least one mikroBUS slot, independent of the own display socket of the board,
-- so a board can offer both TFT_SOCKET and MIKROBUS_SOCKET displays.
SELECT *,
    uid AS item_uid,
    (name) AS item_title
FROM Displays
WHERE (
        (
            (
                (Displays.display_socket == :socket_type)
                AND (Displays.display_socket != 'MIKROBUS_SOCKET')
            )
            OR (Displays.display_socket IS NULL)
            OR (Displays.display_socket == 'NO_DISPLAY')
        )
        AND (
            Displays.uid IN (
                SELECT SDKToDisplay.display_uid
                FROM SDKToDisplay
                WHERE SDKToDisplay.sdk_uid == :sdk_uid
            )
        )
        AND (
            (Displays.name LIKE '%' || :search || '%')
            OR (Displays.uid LIKE '%' || :search || '%')
        )
        AND (
            SELECT Devices.tft_socket
            FROM Devices
            WHERE Devices.uid == :device_uid
                AND Devices.tft_socket == 1
        )
    )
    OR (
        (Displays.display_socket == 'MIKROBUS_SOCKET')
        AND (
            IFNULL(
                (
                    SELECT Boards.mikrobus_count
                    FROM Boards
                    WHERE Boards.uid == :board_uid
                ),
                0
            ) > 0
        )
        AND (
            Displays.uid IN (
                SELECT SDKToDisplay.display_uid
                FROM SDKToDisplay
                WHERE SDKToDisplay.sdk_uid == :sdk_uid
            )
        )
        AND (
            (Displays.name LIKE '%' || :search || '%')
            OR (Displays.uid LIKE '%' || :search || '%')
        )
    )
    OR (
        (Displays.display_socket IS NULL)
        OR (Displays.display_socket == 'NO_DISPLAY')
    )
ORDER BY CASE
        WHEN Displays.uid = "NO_DISPLAY" THEN 1
        ELSE 2
    END,
    name DESC
