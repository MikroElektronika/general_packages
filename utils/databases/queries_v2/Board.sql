-- Boards for a compiler and SDK.
-- Parameters:
--   :search        search text, raw ('' = all)
--   :bare_metal    1 = any device, 0 = only boards with a device mikroSDK supports
--   :compiler_uid  the compiler of the configuration
--   :sdk_uid       the SDK of the configuration
--   :board_uid     the board of the configuration; listed first when it is a custom board ('' = none)

SELECT
    *, uid AS item_uid, (name) AS item_title
FROM
    Boards
WHERE
    uid IN (
        SELECT
            DISTINCT board_uid
        FROM
            BoardToDevice
        WHERE
            device_uid IN (
                SELECT
                    device_uid
                FROM
                    BoardToDevice
                INTERSECT
                SELECT
                    device_uid
                FROM
                    CompilerToDevice
                WHERE
                    compiler_uid = :compiler_uid
                INTERSECT
                SELECT
                    device_uid
                FROM
                    SDKToDevice
                WHERE
                    sdk_uid = :sdk_uid
            )
        INTERSECT
        SELECT
            board_uid
        FROM
            SDKToBoard
        WHERE
            sdk_uid = :sdk_uid
    )
    AND CASE
        WHEN :sdk_uid LIKE '%legacy%' THEN 1
        WHEN CAST(:bare_metal AS INTEGER) = 0 THEN EXISTS (
                SELECT 1
                FROM BoardToDevice btd
                JOIN Devices d ON btd.device_uid = d.uid
                WHERE btd.board_uid = Boards.uid AND d.sdk_support = 1
            )
        WHEN :compiler_uid = 'mchp_xc8' THEN (Boards.uid IN (SELECT board_uid FROM BoardToDevice WHERE BoardToDevice.device_uid IN (SELECT Devices.uid FROM Devices WHERE Devices.necto_config != "")))
        ELSE 1
    END
    AND (
        (Boards.name LIKE '%' || :search || '%')
        OR (Boards.category LIKE '%' || :search || '%')
        OR (Boards.default_device LIKE '%' || :search || '%')
        OR (Boards.soldered_device LIKE '%' || :search || '%')
        OR (Boards.mikrobus_count LIKE '%' || :search || '%')
        OR (Boards.display_socket LIKE '%' || :search || '%')
        OR (Boards.vendor LIKE '%' || :search || '%')
        OR (Boards.uid LIKE '%' || :search || '%')
    )

ORDER BY CASE
        WHEN Boards.uid = :board_uid AND Boards.uid LIKE 'CUSTOM_BOARD_%' THEN 1
        WHEN Boards.uid LIKE 'CUSTOM_BOARD_%' THEN 2
        WHEN Boards.uid LIKE '%generic%' THEN 3 ELSE 4 END, sort_order DESC
