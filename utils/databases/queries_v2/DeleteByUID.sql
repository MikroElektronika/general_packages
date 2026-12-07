-- Deletes a custom board and its links.
-- Parameters:
--   :board_uid  the board
DELETE FROM "Boards" WHERE uid = :board_uid;
DELETE FROM "SDKToBoard" WHERE board_uid = :board_uid;
DELETE FROM "BoardToSocket" WHERE board_uid = :board_uid;
DELETE FROM "BoardToDevice" WHERE board_uid = :board_uid;
