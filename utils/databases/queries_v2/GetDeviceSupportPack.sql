-- The device support package a programmer uses for a device.
-- Parameters:
--   :programmer_uid  the programmer
--   :device_uid      the device
SELECT
    device_support_package
FROM
    ProgrammerToDevice
WHERE
    programer_uid = :programmer_uid
    AND device_uid = :device_uid