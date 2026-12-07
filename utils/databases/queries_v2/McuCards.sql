-- MCUs (MCU cards) of a board for a compiler and SDK.
-- Parameters:
--   :search        search text, raw ('' = all)
--   :bare_metal    1 = any device, 0 = only devices mikroSDK supports
--   :board_uid     the board of the configuration
--   :compiler_uid  the compiler of the configuration
--   :sdk_uid       the SDK of the configuration
SELECT
    *,
    (uid) AS item_uid,
    (name) AS item_title,
    (SUBSTR(package_uid, 0, INSTR(package_uid, '/'))) AS pin_count
FROM
    Devices
    INNER JOIN DeviceToPackage ON Devices.uid == DeviceToPackage.device_uid
WHERE
    uid IN (
        SELECT
            device_uid
        FROM
            BoardToDevice
        WHERE
            board_uid = :board_uid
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
    AND CASE
        WHEN :sdk_uid LIKE '%legacy%' THEN 1
        WHEN CAST(:bare_metal AS INTEGER) = 0 THEN (Devices.sdk_support == 1)
        ELSE 1
    END
    AND CASE
        WHEN :sdk_uid LIKE '%legacy%' THEN 1
        WHEN CAST(:bare_metal AS INTEGER) = 1 THEN 1
        WHEN :compiler_uid = 'mchp_xc8' THEN (Devices.necto_config != "")
        ELSE 1
    END
    AND (
        (Devices.name LIKE '%' || :search || '%')
        OR (Devices.uid LIKE '%' || :search || '%')
        OR (Devices.vendor LIKE '%' || :search || '%')
        OR (Devices.family_uid LIKE '%' || :search || '%')
    )
