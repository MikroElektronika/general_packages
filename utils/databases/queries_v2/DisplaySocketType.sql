-- Display socket type and mikroBUS slot count of a board.
-- Parameters:
--   :board_uid  the board of the configuration
SELECT
    Boards.display_socket,
    Boards.mikrobus_count
FROM
    Boards
WHERE
    Boards.uid = :board_uid
