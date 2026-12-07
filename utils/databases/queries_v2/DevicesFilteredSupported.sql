-- Filtered MCU list for device-first setup flow, gated to supported (released) devices
-- Parameters:
--   :search             search text, raw ('' = no text filter)
--   :vendors            JSON array of vendors ('[]' = no vendor filter)
--   :cores              JSON array of core names ('[]' = no core filter)
--   :flash_min          flash min bytes  (min and max both 0 = no flash filter)
--   :flash_max          flash max bytes
--   :ram_min            RAM min bytes    (min and max both 0 = no RAM filter)
--   :ram_max            RAM max bytes
--   :pins_min           pin count min    (min and max both 0 = no pin filter)
--   :pins_max           pin count max
--   :speed_min          max_speed min, MHz (min and max both 0 = no speed filter)
--   :speed_max          max_speed max, MHz
--   :package_types      JSON array of package types ('[]' = no package filter)
--   :software_supports  JSON array of software supports ('[]' = no software filter)
--   :architectures      JSON array of architectures ('[]' = no architecture filter)
--   :supported_devices  JSON array of supported device uids ('[]' = no gating)

WITH device_pin_counts AS (
    SELECT
        dtp.device_uid,
        CAST(
            SUBSTR(dtp.package_uid, 0, INSTR(dtp.package_uid, '/'))
            AS INTEGER
        ) AS pin_count
    FROM
        DeviceToPackage dtp
    WHERE
        dtp.rowid = (
            SELECT
                MIN(dtp2.rowid)
            FROM
                DeviceToPackage dtp2
            WHERE
                dtp2.device_uid = dtp.device_uid
        )
),
device_package_types AS (
    SELECT
        dtp.device_uid,
        TRIM(
            COALESCE(
                JSON_EXTRACT(pkg.sdk_config, '$._MSDK_PACKAGE_NAME_'),
                JSON_EXTRACT(pkg.sdk_config, '$._MSDK_DIP_SOCKET_TYPE_'),
                ''
            )
        ) AS package_type
    FROM
        DeviceToPackage dtp
        JOIN Packages pkg ON pkg.uid = dtp.package_uid
),
device_software_support AS (
    SELECT
        uid,
        CASE
            WHEN sdk_support = 1 THEN 'mikroSDK'
            ELSE 'Bare metal'
        END AS software_support
    FROM
        Devices
),
device_architecture AS (
    SELECT
        uid,
        'Dual Core' AS architecture
    FROM
        Devices
    WHERE
        TRIM(COALESCE(core_info, '')) != ''
)
SELECT
    Devices.*,
    Devices.uid AS item_uid,
    Devices.name AS item_title,
    COALESCE(device_pin_counts.pin_count, 0) AS pin_count
FROM
    Devices
    LEFT JOIN device_pin_counts ON Devices.uid = device_pin_counts.device_uid
WHERE
    Devices.uid NOT IN (
        SELECT uid FROM DeviceDetails WHERE is_mcu_card = 1
    )
    -- Text search (empty string passes all)
    AND (
        :search = ''
        OR Devices.name LIKE '%' || :search || '%'
        OR Devices.uid LIKE '%' || :search || '%'
        OR Devices.vendor LIKE '%' || :search || '%'
        OR (
            COALESCE(
                JSON_EXTRACT(Devices.sdk_config, '$.CORE_NAME'),
                ''
            ) LIKE '%' || :search || '%'
        )
        OR CAST(CAST(Devices.ram AS INTEGER) / 1024 AS TEXT) LIKE '%' || :search || '%'
        OR CAST(CAST(Devices.flash AS INTEGER) / 1024 AS TEXT) LIKE '%' || :search || '%'
        OR Devices.max_speed LIKE '%' || :search || '%'
        OR CAST(COALESCE(device_pin_counts.pin_count, 0) AS TEXT) LIKE '%' || :search || '%'
    )
    -- Each list filter: an empty JSON array skips it
    AND (
        IFNULL(json_array_length(:vendors), 0) = 0
        OR Devices.vendor IN (SELECT value FROM json_each(:vendors))
    )
    AND (
        IFNULL(json_array_length(:cores), 0) = 0
        OR COALESCE(JSON_EXTRACT(Devices.sdk_config, '$.CORE_NAME'), '') IN (
            SELECT value FROM json_each(:cores)
        )
    )
    -- Flash range filter (both 0 = no filter)
    AND (
        (CAST(:flash_min AS INTEGER) = 0 AND CAST(:flash_max AS INTEGER) = 0)
        OR CAST(Devices.flash AS INTEGER) BETWEEN CAST(:flash_min AS INTEGER) AND CAST(:flash_max AS INTEGER)
    )
    -- RAM range filter (both 0 = no filter)
    AND (
        (CAST(:ram_min AS INTEGER) = 0 AND CAST(:ram_max AS INTEGER) = 0)
        OR CAST(Devices.ram AS INTEGER) BETWEEN CAST(:ram_min AS INTEGER) AND CAST(:ram_max AS INTEGER)
    )
    -- Pin count range filter (both 0 = no filter)
    AND (
        (CAST(:pins_min AS INTEGER) = 0 AND CAST(:pins_max AS INTEGER) = 0)
        OR COALESCE(device_pin_counts.pin_count, 0) BETWEEN CAST(:pins_min AS INTEGER) AND CAST(:pins_max AS INTEGER)
    )
    -- Max speed range filter (both 0 = no filter)
    AND (
        (CAST(:speed_min AS INTEGER) = 0 AND CAST(:speed_max AS INTEGER) = 0)
        OR COALESCE(CAST(TRIM(Devices.max_speed) AS INTEGER), 0) BETWEEN CAST(:speed_min AS INTEGER) AND CAST(:speed_max AS INTEGER)
    )
    AND (
        IFNULL(json_array_length(:package_types), 0) = 0
        OR EXISTS (
            SELECT
                1
            FROM
                device_package_types dpt
            WHERE
                dpt.device_uid = Devices.uid
                AND dpt.package_type IN (SELECT value FROM json_each(:package_types))
        )
    )
    AND (
        IFNULL(json_array_length(:software_supports), 0) = 0
        OR EXISTS (
            SELECT
                1
            FROM
                device_software_support dss
            WHERE
                dss.uid = Devices.uid
                AND dss.software_support IN (SELECT value FROM json_each(:software_supports))
        )
    )
    AND (
        IFNULL(json_array_length(:architectures), 0) = 0
        OR EXISTS (
            SELECT
                1
            FROM
                device_architecture da
            WHERE
                da.uid = Devices.uid
                AND da.architecture IN (SELECT value FROM json_each(:architectures))
        )
    )
    -- Supported-devices filter: an empty :supported_devices skips it
    AND (
        IFNULL(json_array_length(:supported_devices), 0) = 0
        OR Devices.uid IN (SELECT value FROM json_each(:supported_devices))
    )
ORDER BY
    Devices.uid;
