-- Whether a compiler supports a device.
-- Parameters:
--   :compiler_uid  the compiler
--   :device_uid    the device
SELECT
    1
FROM
    CompilerToDevice
WHERE
    compiler_uid = :compiler_uid
    AND device_uid = :device_uid
LIMIT
    1;
