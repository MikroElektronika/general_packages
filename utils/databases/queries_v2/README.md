# Setup queries with bound parameters (`queries_v2`)

The `.sql` files NECTO runs from this release on. Every named query takes **named, bound
parameters** (`:board_uid`, `:search`, ...) instead of `%1`, `%2`, ... filled into the SQL text,
and no query reads the old `Selected*` tables (`SelectedBoard`, `SelectedDevice`,
`SelectedCompiler`, `SelectedSDK`, `SelectedDisplay`, `SelectedProgrammer`,
`SelectedBuildSystem`); those values are parameters now too. No file here uses `%N`.

## Package layout: both sets in one package

One database package serves old and new NECTO builds, so it carries both sets side by side:

```
databases/
  queries/      old %N set, unchanged; released NECTO builds read only this folder
  queries_v2/   this folder, complete; new NECTO builds read only this folder
```

- **Ship this folder as `databases/queries_v2/`, next to `databases/queries/`.** Do not change
  or delete anything in `databases/queries/`: released NECTO builds still need every file there.
- **Never put these files inside `databases/queries/`**, not in a subfolder and not under
  another file name. Released NECTO builds read `databases/queries` *including subfolders*
  and name each query after the file name up to its *first* dot, so `queries/v2/Board.sql`
  and `queries/Board.v2.sql` are both read as `Board` and can replace the old query.
- **This folder is complete on its own.** New NECTO builds do not fall back to
  `databases/queries/`; a query missing here fails instead of silently running the old `%N`
  text. Add every new or changed query here.
- **The next incompatible change gets a new folder** (`queries_v3`) beside these two.
- `databases/queries/` can be dropped from the package once no supported NECTO build reads it.

The tables below list how this set differs from `databases/queries/`.

## Changed files (same name as in `queries/`)

### Queries that read Selected* tables

| Query | Parameters |
|---|---|
| `Board` | `:search` `:bare_metal` `:compiler_uid` `:sdk_uid` `:board_uid` |
| `BoardByDeviceSupported` | `:search` `:device_uid` `:bare_metal` `:sdk_uid` `:supported_boards` |
| `BoardByDeviceFilteredSupported` | as above + `:vendors` `:categories` `:display_sockets` `:mikrobus_filter` `:mikrobus_min` `:mikrobus_max` |
| `BoardsFallbackSupported` | `:search` `:supported_boards` `:board_uid` |
| `BoardsFilteredSupported` | `:search` `:vendors` `:categories` `:display_sockets` `:mikrobus_filter` `:mikrobus_min` `:mikrobus_max` `:supported_boards` `:board_uid` |
| `BuiltInDisplay` | `:board_uid` `:sdk_uid` |
| `CustomBoardDevices` | `:package_filter` `:search` `:bare_metal` `:sdk_uid` |
| `CustomBoardDevicesCompiler` | `:package_filter` `:compiler_uid` `:search` `:sdk_uid` |
| `CustomBoardDevicesFromEdit` | `:package_filter` `:compiler_uid` `:search` `:sdk_uid` `:device_uid` |
| `DebuggerToDevice` | `:device_uid` |
| `DevicesConfig` | `:package_type` `:search` `:board_uid` |
| `DisplaySocket` | `:search` `:socket_type` `:sdk_uid` `:device_uid` `:board_uid` |
| `DisplaySocketType` | `:board_uid` |
| `McuCards` | `:search` `:bare_metal` `:board_uid` `:compiler_uid` `:sdk_uid` |
| `Programmer` | `:device_uid` `:compiler_uid` `:search` |
| `SDK` | `:compiler_uid` |
| `SolderedDevice` | `:board_uid` |

### Other queries that used `%N`

| Query | Parameters |
|---|---|
| `BoardDefaultDevice` | `:board_uid` |
| `BoardSupportsDevice` | `:board_uid` `:device_uid` |
| `ClearInstalled` | `{table}` |
| `Compiler` | `:search` |
| `CompilerCompatibleWithDevice` | `:compiler_uid` `:device_uid` |
| `CompilerUidForDevice` | `:device_uid` |
| `DeleteByUID` | `:board_uid` |
| `DevicePackage` | `:package_uid` |
| `DevicesConfigSupported` | `:search` `:supported_devices` |
| `DevicesFilteredSupported` | `:search` `:vendors` `:cores` `:flash_min` `:flash_max` `:ram_min` `:ram_max` `:pins_min` `:pins_max` `:speed_min` `:speed_max` `:package_types` `:software_supports` `:architectures` `:supported_devices` |
| `DeviceUidByDetailUid` | `:detail_uid` |
| `GetBy` | `{table}` `{column}` `:value` |
| `GetByUID` | `{table}` `:uid` |
| `GetDeviceSupportPack` | `:programmer_uid` `:device_uid` |
| `GetPackageByUID` | `:device_uid` `:board_uid` |
| `ProgrammerCompatibleWithDevice` | `:programmer_uid` `:compiler_uid` `:device_uid` |
| `SDKForCompiler` | `:compiler_uid` |
| `UpdateInstalled` | `{table}` `:uid` |

Each file's header comment describes its parameters.

## New file (not in `queries/`)

| Query | Parameters | Replaces |
|---|---|---|
| `BoardSocket` | `:board_uid` | `SelectedBoardSocket` |

## Files not carried over from `queries/`

Keep them in `queries/` for released builds; new builds do not use them.

Selected* table plumbing, no longer used:

- `CreateSelectedTable`, `GetSelected`, `DropTable`
- `CreateEmptySelectedBoard`, `CreateEmptySelectedDevice`, `CreateEmptySelectedDisplay`, `CreateEmptySelectedProgrammer`
- `SelectedBoardSocket` (now `BoardSocket`)

Queries NECTO never calls, dropped instead of converted:

- `Devices`, `CountOfDevices`, `CountOfCustomBoardDevices`
- `BoardsFallback`, `BoardsFiltered`, `BoardByDevice`, `BoardByDeviceFiltered`
- `CompilerVendors`, `DevicesFiltered`, `DevicesConfigAllPackages`, `SdkSupportedFamilies`, `PackagesForDevice`



## Unchanged files kept here

No parameters, same text as in `queries/`, but NECTO still calls them, so this folder carries
them too.

| Query | Used by |
|---|---|
| `CustomBoardSDKAll` | custom board tool, SDK combo (empty combo = no MCUs listed) |
| `BoardFilterOptions` | board page filter panel |
| `DevicesFilterOptions` | MCU page filter panel |
| `NoDisplay` | display page, setup manager, build automation tools |

## Parameter rules

- **Values are named and bound** (`QSqlQuery::prepare` + `bindValue`), never pasted into
  the SQL text. A name may appear several times in one query.
- **Text is passed raw.** Do not double `'`; binding handles quoting. Search is
  `LIKE '%' || :search || '%'`, where `''` matches everything.
- **Lists are JSON arrays** (`'["MIKROE","ST"]'`), read with `json_each`. An empty array
  (`'[]'`) turns that filter off, which replaces the old separate "filter active" flags for
  lists.
- **Flags and numbers** (`:bare_metal`, the ranges) are `CAST(... AS INTEGER)` in the SQL,
  so binding `"0"` and `0` behaves the same.
- **Table and column names can't be bound.** Write them as `"{table}"` or `"{column}"`
  (braces, inside double quotes). NECTO accepts only a plain name
  (`[A-Za-z_][A-Za-z0-9_]*`) there and refuses the query otherwise.
- **Avoid `'` in comments.** NECTO strips comments before preparing a query, but Qt finds
  placeholders by scanning the text and does not recognise `--` comments, so an unbalanced
  `'` in a comment would hide every placeholder after it.

## Behaviour changes

- `CustomBoardDevicesFromEdit`: the ram/flash/speed/pin search terms compared against `%2`
  (the compiler uid) instead of the search text, so with an empty compiler (`LIKE '%%'`)
  every device matched any search. They now use `:search`.
- `DebuggerToDevice`: NECTO already passed the MCU uid, but the old query ignored it and
  read `SelectedDevice`. It now uses `:device_uid`.
- `Compiler` called without a search text kept a literal `'%%1%'` in the SQL, which matched
  only compilers whose name or version contains a "1". `:search` = `''` now lists them all.

## Verification

Two scripts run each old query (Selected* tables filled where needed, `%N` filled in the
way NECTO did) and each new query (bound parameters) with the Qt 6.9.1 SQLite driver on a
copy of `necto_db.db`, and compare the rows:

```
python3 -I verify_equivalence.py        <copy of necto_db.db> <old queries dir> <this dir>
python3 -I verify_equivalence_values.py <copy of necto_db.db> <old queries dir> <this dir>
```

Run against the 2026-11-24 `necto_db.db`:

- `verify_equivalence.py` (the queries that read Selected* tables): 710 of 720 cases
  returned identical rows. The cases cover 6 setups (MCU card board, soldered-MCU board,
  XC8 + EasyPIC, legacy SDK, TFT-socket MCU, empty selection), three search texts,
  bare-metal on and off, and the list, mikroBUS and supported-board filters. The other 10
  cases are all the `CustomBoardDevicesFromEdit` fix above.
- `verify_equivalence_values.py` (the other converted queries): 230 of 230 cases returned
  identical rows. It covers boards × devices × compilers × programmers, unknown uids, every
  device filter (lists, ranges, supported-device gating), the identifier queries
  (`GetByUID`, `GetBy`) and `ClearInstalled` / `UpdateInstalled` on scratch tables.
  `DeleteByUID` deletes rows, so it is not run.
