-- Custom Board Devices query
-- Parameters:
--   :package_filter  package uid search text ('' = all packages)
--   :search          search text, raw ('' = all)
--   :bare_metal      1 = any device, 0 = only devices mikroSDK supports
--   :sdk_uid         the SDK of the configuration
SELECT
    -- item_uid is used by NECTO to diferentiate between items, and item_title is used to display item title in
    *,
    (uid || '|' || replace(package_uid, '/', '|')) AS item_uid,
    (uid || '|' || replace(package_uid, '/', '|')) AS item_title,
    (SUBSTR(package_uid, 0, INSTR(package_uid, '/'))) AS pin_count
FROM
Devices
    LEFT JOIN DeviceToPackage ON Devices.uid == DeviceToPackage.device_uid
    AND DeviceToPackage.package_uid LIKE '%' || :package_filter || '%'
WHERE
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
    AND CASE
        WHEN :sdk_uid LIKE '%legacy%' THEN 1
        WHEN CAST(:bare_metal AS INTEGER) = 0 THEN (Devices.sdk_support == 1)
        ELSE 1
    END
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
ORDER BY Devices.uid
