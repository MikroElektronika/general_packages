-- Custom Board Devices query, editing a custom board: its MCU listed first
-- Parameters:
--   :package_filter  package uid search text ('' = all packages)
--   :compiler_uid    the compiler of the configuration ('' = any compiler)
--   :search          search text, raw ('' = all)
--   :sdk_uid         the SDK of the configuration
--   :device_uid      the MCU of the custom board, listed first
SELECT
    -- item_uid is used by NECTO to diferentiate between items, and item_title is used to display item title in
    *,
    (uid || '|' || replace(package_uid, '/', '|')) AS item_uid,
    (uid || '|' || replace(package_uid, '/', '|')) AS item_title,
    (SUBSTR(package_uid, 0, INSTR(package_uid, '/'))) AS pin_count
FROM
CompilerToDevice
    JOIN Devices ON Devices.uid = CompilerToDevice.device_uid
    LEFT JOIN DeviceToPackage ON Devices.uid == DeviceToPackage.device_uid
    AND DeviceToPackage.package_uid LIKE '%' || :package_filter || '%'
WHERE
    (CompilerToDevice.compiler_uid = :compiler_uid OR :compiler_uid = '')
    AND
    uid NOT IN (
        SELECT
            device_uid
        FROM
            DeviceToSocket
        WHERE
            (socket_uid == 'SIBRAIN_SOCKET')
            OR (socket_uid == 'MCU_CARD_V7')
            OR (socket_uid == 'M2_SOCKET')
    )
    AND (
        uid IN (
            SELECT
                device_uid
            FROM
                SDKToDevice
            WHERE
                sdk_uid = :sdk_uid
        )
    )
    AND
    (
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
            COALESCE(
                SUBSTR(DeviceToPackage.package_uid, 0, INSTR(DeviceToPackage.package_uid, '/')),
                ''
            ) LIKE '%' || :search || '%'
        )
    )
ORDER BY CASE WHEN Devices.uid = :device_uid THEN 2 ELSE 1 END DESC
