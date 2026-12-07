-- Whether a programmer supports a device with a compiler.
-- Parameters:
--   :programmer_uid  the programmer
--   :compiler_uid    the compiler
--   :device_uid      the device
SELECT
    1
FROM
    ProgrammerToDevice ptd
JOIN
    CompilerToProgrammer ctp ON ctp.programmer_uid = ptd.programer_uid
WHERE
    ptd.programer_uid = :programmer_uid
    AND ptd.device_uid = :device_uid
    AND ptd.device_support_package != '[""]'
    AND ctp.compiler_uid = :compiler_uid
LIMIT
    1;
