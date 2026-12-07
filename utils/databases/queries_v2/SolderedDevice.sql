-- The MCU soldered on a board, with its package.
-- Parameters:
--   :board_uid  the board of the configuration
WITH CurrentBoard AS (
    SELECT * FROM Boards WHERE uid = :board_uid
)
SELECT
    Devices.*,
    (Devices.uid || '|' || replace(package_uid, '/', '|')) AS item_uid,
    (Devices.uid || '|' || replace(package_uid, '/', '|')) AS item_title,
    (SUBSTR(package_uid,0, INSTR(package_uid, '/') )) AS pin_count,
    CurrentBoard.soldered_device,
    CurrentBoard.package_uid,
    Packages.stm_sdk_config AS package_stm_sdk_config,
    Packages.sdk_config AS package_sdk_config
FROM
    CurrentBoard

INNER JOIN Packages ON CurrentBoard.package_uid = Packages.uid
INNER JOIN Devices ON CurrentBoard.soldered_device = Devices.uid
