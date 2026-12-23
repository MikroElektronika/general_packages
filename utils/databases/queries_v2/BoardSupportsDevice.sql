-- Whether a board carries a device: soldered, listed (generic boards included), or on an MCU card.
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
            )
    ) AS supported;
