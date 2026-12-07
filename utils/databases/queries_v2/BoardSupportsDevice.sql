-- Whether a board carries a device: soldered, listed, on an MCU card, or the generic board of
-- the device family.
-- Parameters:
--   :board_uid   the board
--   :device_uid  the device
WITH selected_mcu_cards AS (
    SELECT
        dd.uid
    FROM
        DeviceDetails dd
    WHERE
        dd.is_mcu_card = 1
        AND dd.device_uid = :device_uid
)
SELECT
    EXISTS(
        SELECT
            1
        FROM
            Boards
        WHERE
            Boards.uid = :board_uid
            AND (
                Boards.soldered_device = :device_uid
                OR EXISTS (
                    SELECT
                        1
                    FROM
                        BoardToDevice btd
                    WHERE
                        btd.board_uid = Boards.uid
                        AND btd.device_uid = :device_uid
                )
                OR EXISTS (
                    SELECT
                        1
                    FROM
                        BoardToDevice btd
                    WHERE
                        btd.board_uid = Boards.uid
                        AND btd.device_uid IN (SELECT uid FROM selected_mcu_cards)
                )
                OR Boards.uid = (
                    CASE
                        WHEN (
                            SELECT
                                family_uid
                            FROM
                                Devices
                            WHERE
                                uid = :device_uid
                        ) LIKE '%ARM%' THEN 'GENERIC_ARM_BOARD'
                        WHEN (
                            SELECT
                                family_uid
                            FROM
                                Devices
                            WHERE
                                uid = :device_uid
                        ) LIKE '%PIC%' THEN 'GENERIC_PIC_BOARD'
                        WHEN (
                            SELECT
                                family_uid
                            FROM
                                Devices
                            WHERE
                                uid = :device_uid
                        ) LIKE '%DSPIC%' THEN 'GENERIC_DSPIC_BOARD'
                        WHEN (
                            SELECT
                                family_uid
                            FROM
                                Devices
                            WHERE
                                uid = :device_uid
                        ) LIKE '%AVR%' THEN 'GENERIC_AVR_BOARD'
                        WHEN (
                            SELECT
                                family_uid
                            FROM
                                Devices
                            WHERE
                                uid = :device_uid
                        ) LIKE '%RISCV%' THEN 'GENERIC_RISCV_BOARD'
                        ELSE NULL
                    END
                )
            )
    ) AS supported;
