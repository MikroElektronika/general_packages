-- Devices query (pure MCU list for devices-first setup flow)
-- Parameters:
--   :package_type  'DIP' for a DIP socket board, '' otherwise
--   :search        search text, raw ('' = all)
--   :board_uid     the board of the configuration; its sockets pick the DIP package ('' = none)
WITH device_pin_counts AS (
    SELECT
        dtp.device_uid,
        dtp.package_uid,
        CAST(
            SUBSTR(dtp.package_uid, 0, INSTR(dtp.package_uid, '/'))
            AS INTEGER
        ) AS pin_count
    FROM
        DeviceToPackage dtp
    WHERE
        dtp.rowid = (
            -- One package per device. On a DIP socket board (:package_type = 'DIP'): the DIP package that
            -- fits one of the sockets of the board, then any DIP package, then the first package. Otherwise the
            -- first package. Without this, a DIP board got e.g. 28/QFN and an empty _MSDK_DIP_SOCKET_TYPE_.
            SELECT
                dtp2.rowid
            FROM
                DeviceToPackage dtp2
                LEFT JOIN Packages pkg2 ON pkg2.uid = dtp2.package_uid
            WHERE
                dtp2.device_uid = dtp.device_uid
            ORDER BY
                CASE
                    WHEN :package_type = '' THEN 0
                    WHEN JSON_EXTRACT(pkg2.sdk_config, '$._MSDK_DIP_SOCKET_TYPE_') IN (
                        SELECT socket_uid FROM BoardToSocket
                        WHERE board_uid = :board_uid
                    ) THEN 0
                    WHEN dtp2.package_uid LIKE '%' || :package_type || '%' THEN 1
                    ELSE 2
                END,
                dtp2.rowid
            LIMIT 1
        )
)
SELECT
    Devices.*,
    Devices.uid AS item_uid,
    Devices.name AS item_title,
    device_pin_counts.package_uid AS package_uid,
    COALESCE(device_pin_counts.pin_count, 0) AS pin_count
FROM
    Devices
    LEFT JOIN device_pin_counts ON Devices.uid = device_pin_counts.device_uid
WHERE
    -- Exclude MCU-card wrapper entries (e.g. MCU_CARD_*, SIBRAIN_*), keep standalone MCU rows.
    Devices.uid NOT IN (
        SELECT uid
        FROM DeviceDetails
        WHERE is_mcu_card = 1
    )
    AND (
        (Devices.name LIKE '%' || :search || '%')
        OR (Devices.uid LIKE '%' || :search || '%')
        OR (Devices.vendor LIKE '%' || :search || '%')
        OR (Devices.family_uid LIKE '%' || :search || '%')
        OR (Devices.ram LIKE '%' || :search || '%')
        OR (CAST(CAST(Devices.ram AS INTEGER) / 1024 AS TEXT) LIKE '%' || :search || '%')
        OR (CAST(CAST(Devices.ram AS INTEGER) / 1024 / 1024 AS TEXT) LIKE '%' || :search || '%')
        OR (CAST(CAST(Devices.ram AS INTEGER) / 1024 / 1024 / 1024 AS TEXT) LIKE '%' || :search || '%')
        OR (Devices.flash LIKE '%' || :search || '%')
        OR (Devices.max_speed LIKE '%' || :search || '%')
        OR (
            CAST(
                COALESCE(device_pin_counts.pin_count, 0)
                AS TEXT
            ) LIKE '%' || :search || '%'
        )
    )
ORDER BY
    Devices.uid;
