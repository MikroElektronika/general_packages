-- Sockets of a board.
-- Parameters:
--   :board_uid  the board of the configuration
SELECT
    socket_uid
FROM
    BoardToSocket
WHERE
    board_uid = :board_uid
