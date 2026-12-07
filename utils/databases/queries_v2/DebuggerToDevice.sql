-- Debuggers supporting a device.
-- Parameters:
--   :device_uid  the MCU of the configuration
SELECT
    *
FROM
    DebuggerToDevice
WHERE
    device_uid = :device_uid
