-- Boards compatible with an MCU, gated to supported (released) boards.
-- Parameters:
--   :search            search text, raw ('' = no text filter)
--   :device_uid        the MCU of the configuration
--   :bare_metal        1 = any device, 0 = only boards with a device mikroSDK supports
--   :sdk_uid           the SDK of the configuration
--   :supported_boards  JSON array of supported (released) board names ('[]' = no gating)

WITH current_device AS (
    SELECT :device_uid AS uid
),
current_mcu_cards AS (
    SELECT dd.uid
    FROM DeviceDetails dd
    WHERE dd.is_mcu_card = 1
      AND dd.device_uid = (SELECT uid FROM current_device)
)
SELECT DISTINCT
    Boards.*,
    Boards.uid  AS item_uid,
    Boards.name AS item_title
FROM Boards
WHERE
(
    /* 1) Boards with soldered MCU */
    Boards.soldered_device = (SELECT uid FROM current_device)

    /* 2) Boards directly supporting the selected MCU */
    OR EXISTS (
        SELECT 1
        FROM BoardToDevice btd
        WHERE btd.board_uid = Boards.uid
          AND btd.device_uid = (SELECT uid FROM current_device)
    )

    /* 3) Boards supporting MCU-card variant(s) of selected MCU */
    OR EXISTS (
        SELECT 1
        FROM BoardToDevice btd
        WHERE btd.board_uid = Boards.uid
          AND btd.device_uid IN (SELECT uid FROM current_mcu_cards)
    )

    /* 4) Family generic board */
    OR Boards.uid = (
        CASE
            WHEN (
                SELECT family_uid FROM Devices WHERE uid = (SELECT uid FROM current_device)
            ) LIKE '%ARM%' THEN 'GENERIC_ARM_BOARD'
            WHEN (
                SELECT family_uid FROM Devices WHERE uid = (SELECT uid FROM current_device)
            ) LIKE '%PIC%' THEN 'GENERIC_PIC_BOARD'
            WHEN (
                SELECT family_uid FROM Devices WHERE uid = (SELECT uid FROM current_device)
            ) LIKE '%DSPIC%' THEN 'GENERIC_DSPIC_BOARD'
            WHEN (
                SELECT family_uid FROM Devices WHERE uid = (SELECT uid FROM current_device)
            ) LIKE '%AVR%' THEN 'GENERIC_AVR_BOARD'
            WHEN (
                SELECT family_uid FROM Devices WHERE uid = (SELECT uid FROM current_device)
            ) LIKE '%RISCV%' THEN 'GENERIC_RISCV_BOARD'
            ELSE NULL
        END
    )
)
AND CASE
    WHEN :sdk_uid LIKE '%legacy%' THEN 1
    WHEN CAST(:bare_metal AS INTEGER) = 0 THEN EXISTS (
        SELECT 1
        FROM BoardToDevice btd
        JOIN Devices d ON btd.device_uid = d.uid
        WHERE btd.board_uid = Boards.uid AND d.sdk_support = 1
    )
    ELSE 1
END
AND
(
    Boards.name LIKE '%' || :search || '%'
    OR Boards.uid LIKE '%' || :search || '%'
    OR Boards.category LIKE '%' || :search || '%'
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
    Boards.sort_order DESC,
    Boards.name;
