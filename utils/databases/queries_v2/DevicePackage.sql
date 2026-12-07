-- A package, by uid.
-- Parameters:
--   :package_uid  the package
SELECT * FROM Packages WHERE Packages.uid = :package_uid
