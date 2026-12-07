-- The device of a DeviceDetails row (an MCU card).
-- Parameters:
--   :detail_uid  the DeviceDetails uid
SELECT
    device_uid
FROM
    DeviceDetails
WHERE
    uid = :detail_uid
LIMIT
    1;
