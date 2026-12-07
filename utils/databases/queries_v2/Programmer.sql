-- Installed programmers supporting a device with a compiler.
-- Parameters:
--   :device_uid    the MCU of the configuration
--   :compiler_uid  the compiler of the configuration
--   :search        search text on the programmer name, raw ('' = all)
SELECT
    *,
    (uid) AS item_uid,
    (name) AS item_title
FROM
    Programmers
WHERE
    Programmers.uid IN (
        SELECT
            programer_uid
        FROM
            ProgrammerToDevice
        WHERE
            device_uid = :device_uid
            AND device_support_package != '[""]'
    )
    AND Programmers.uid IN (
        SELECT
            programmer_uid
        FROM
            CompilerToProgrammer
        WHERE
            compiler_uid = :compiler_uid
    )
    AND Programmers.installed = 1
    AND Programmers.name LIKE '%' || :search || '%'
