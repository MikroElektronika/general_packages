# Compares the converted queries (bound :name / {name} parameters) with the old %N ones on a copy of
# necto_db.db, for the queries that did not read Selected* tables (see verify_equivalence.py for those).
# Usage: python3 -I verify_equivalence_values.py <necto_db.db copy> <old queries dir> <new queries dir>
# Needs PySide6. It creates scratch tables T_old / T_new in the db: use a copy.
import sys, re, json
from PySide6.QtCore import QCoreApplication
from PySide6.QtSql import QSqlDatabase, QSqlQuery
OLD, NEW = sys.argv[2], sys.argv[3]
app = QCoreApplication(sys.argv)
db = QSqlDatabase.addDatabase("QSQLITE"); db.setDatabaseName(sys.argv[1]); db.open()
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
def rows(q):
    out = []; n = q.record().count()
    while q.next(): out.append(tuple(str(q.value(i)) for i in range(n)))
    return out
def old(name, args):
    sql = open(f"{OLD}/{name}.sql").read()
    sql = re.sub(r"%([0-9]+)", lambda m: args[int(m.group(1))-1] if 0 < int(m.group(1)) <= len(args) else m.group(0), sql)
    q = QSqlQuery(db)
    return rows(q) if q.exec(sql) else "ERR " + q.lastError().text()
def strip(sql):
    out, i = [], 0
    while i < len(sql):
        c = sql[i]
        if sql.startswith("--", i):
            while i < len(sql) and sql[i] != "\n": i += 1
        elif sql.startswith("/*", i):
            e = sql.find("*/", i + 2); i = len(sql) if e < 0 else e + 2; out.append(" ")
        elif c in "'\"`":
            j = i + 1
            while j < len(sql):
                if sql[j] == c:
                    if j + 1 < len(sql) and sql[j+1] == c: j += 2; continue
                    break
                j += 1
            out.append(sql[i:j+1]); i = j + 1
        else: out.append(c); i += 1
    return "".join(out)
def new(name, params):
    sql = strip(open(f"{NEW}/{name}.sql").read())
    for ident in set(re.findall(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", sql)):
        v = str(params.get(ident, ""))
        assert IDENT.match(v), (ident, v)
        sql = sql.replace("{" + ident + "}", v)
    q = QSqlQuery(db)
    if not q.prepare(sql): return "PREP " + q.lastError().text()
    for k in set(re.findall(r"(?<![:\w]):([A-Za-z_]\w*)", sql)):
        v = params.get(k, "")
        if isinstance(v, list): v = json.dumps(v)
        q.bindValue(":" + k, v)
    return rows(q) if q.exec() else "ERR " + q.lastError().text()
def first(sql):
    q = QSqlQuery(db); q.exec(sql); return str(q.value(0)) if q.next() else ""
total = fails = 0
def check(label, o, n):
    global total, fails; total += 1
    if o != n:
        fails += 1
        d = "" if isinstance(o, str) or isinstance(n, str) else f" only_old={[r[:1] for r in o if r not in n][:3]} only_new={[r[:1] for r in n if r not in o][:3]}"
        print(f"DIFF {label}: old={o if isinstance(o,str) else len(o)} new={n if isinstance(n,str) else len(n)}{d}")
devices = ["STM32F407ZG", "PIC18F45K22", "PIC10F320", first("SELECT uid FROM Devices WHERE core_info != '' LIMIT 1"), "NOPE"]
boards = ["FUSION_FOR_ARM_V8", "EASYPIC_V8", "MIKROMEDIA_3_FOR_STM32F4_CAPACITIVE", first("SELECT uid FROM Boards WHERE uid LIKE 'GENERIC_%' LIMIT 1"), "PICDEM_LAB_II", "NOPE"]
compilers = ["gcc_arm_none_eabi", "mchp_xc8", "clang-llvm", "NOPE"]
cards = [r for r in [first("SELECT uid FROM DeviceDetails WHERE is_mcu_card=1 LIMIT 1"), "NOPE"]]
packages = [first("SELECT uid FROM Packages LIMIT 1"), "28/SPDIP", "NOPE"]
progs = ["codegrip", "mplab", "NOPE"]
for b in boards:
    check(f"BoardDefaultDevice {b}", old("BoardDefaultDevice", [b]), new("BoardDefaultDevice", {"board_uid": b}))
    for d in devices:
        check(f"BoardSupportsDevice {b} {d}", old("BoardSupportsDevice", [b, d]), new("BoardSupportsDevice", {"board_uid": b, "device_uid": d}))
        check(f"GetPackageByUID {d} {b}", old("GetPackageByUID", [d, b]), new("GetPackageByUID", {"device_uid": d, "board_uid": b}))
    check(f"DeleteByUID-free GetBy Boards {b}", old("GetBy", ["Boards", "uid", b]), new("GetBy", {"table": "Boards", "column": "uid", "value": b}))
for d in devices:
    check(f"GetPackageByUID {d} (no board)", old("GetPackageByUID", [d]), new("GetPackageByUID", {"device_uid": d}))
    check(f"CompilerUidForDevice {d}", old("CompilerUidForDevice", [d]), new("CompilerUidForDevice", {"device_uid": d}))
    for c in compilers:
        check(f"CompilerCompatibleWithDevice {c} {d}", old("CompilerCompatibleWithDevice", [c, d]), new("CompilerCompatibleWithDevice", {"compiler_uid": c, "device_uid": d}))
        for p in progs:
            check(f"ProgrammerCompatibleWithDevice {p} {c} {d}", old("ProgrammerCompatibleWithDevice", [p, c, d]), new("ProgrammerCompatibleWithDevice", {"programmer_uid": p, "compiler_uid": c, "device_uid": d}))
    for p in progs:
        check(f"GetDeviceSupportPack {p} {d}", old("GetDeviceSupportPack", [p, d]), new("GetDeviceSupportPack", {"programmer_uid": p, "device_uid": d}))
for c in cards: check(f"DeviceUidByDetailUid {c}", old("DeviceUidByDetailUid", [c]), new("DeviceUidByDetailUid", {"detail_uid": c}))
for c in compilers: check(f"SDKForCompiler {c}", old("SDKForCompiler", [c]), new("SDKForCompiler", {"compiler_uid": c}))
for s in ["", "GCC", "13"]: check(f"Compiler '{s}'", old("Compiler", [s]), new("Compiler", {"search": s}))
for p in packages: check(f"DevicePackage {p}", old("DevicePackage", [p]), new("DevicePackage", {"package_uid": p}))
for t, u in [("Devices", "STM32F407ZG"), ("Boards", "EASYPIC_V8"), ("SDKs", "mikrosdk_v2111"), ("Compilers", "gcc_arm_none_eabi"), ("Devices", "NOPE")]:
    check(f"GetByUID {t} {u}", old("GetByUID", [t, u]), new("GetByUID", {"table": t, "uid": u}))
def sqlin(l): return ",".join(f"'{v}'" for v in l) if l else "''"
def fl(l): return "1" if l else "0"
sup = [first("SELECT uid FROM Devices WHERE uid LIKE 'STM32F4%' LIMIT 1"), "PIC18F45K22"]
for s in ["", "STM32", "512"]:
    for sp in ([], sup):
        check(f"DevicesConfigSupported '{s}' sup={len(sp)}", old("DevicesConfigSupported", ["", s, fl(sp), sqlin(sp)]), new("DevicesConfigSupported", {"search": s, "supported_devices": sp}))
filters = [dict(), dict(vendors=["STMicroelectronics"]), dict(cores=["M4EF"], flash=(0, 1048576)), dict(ram=(1024, 200000), pins=(28, 64)), dict(packages=["LQFP144_STM"], software=["mikroSDK"]), dict(arch=["Dual Core"]), dict(speed=(48, 200), software=["Bare metal"])]
for s in ["", "STM32"]:
    for f in filters:
        for sp in ([], sup):
            fmn, fmx = f.get("flash", (0, 0)); rmn, rmx = f.get("ram", (0, 0)); pmn, pmx = f.get("pins", (0, 0)); smn, smx = f.get("speed", (0, 0))
            v, c, pk, sw, ar = f.get("vendors", []), f.get("cores", []), f.get("packages", []), f.get("software", []), f.get("arch", [])
            oargs = [s, sqlin(v), sqlin(c), str(fmn), str(fmx), str(rmn), str(rmx), str(pmn), str(pmx), fl(v), fl(c), sqlin(pk), fl(pk), sqlin(sw), fl(sw), sqlin(ar), fl(ar), str(smn), str(smx), fl(sp), sqlin(sp)]
            nargs = dict(search=s, vendors=v, cores=c, flash_min=fmn, flash_max=fmx, ram_min=rmn, ram_max=rmx, pins_min=pmn, pins_max=pmx, speed_min=smn, speed_max=smx, package_types=pk, software_supports=sw, architectures=ar, supported_devices=sp)
            check(f"DevicesFilteredSupported '{s}' {f} sup={len(sp)}", old("DevicesFilteredSupported", oargs), new("DevicesFilteredSupported", nargs))
# updates on a scratch copy of the table
q = QSqlQuery(db)
for t in ["Compilers", "SDKs"]:
    q.exec(f"DROP TABLE IF EXISTS T_old"); q.exec(f"DROP TABLE IF EXISTS T_new")
    q.exec(f"CREATE TABLE T_old AS SELECT * FROM {t}"); q.exec(f"CREATE TABLE T_new AS SELECT * FROM {t}")
    old("ClearInstalled", ["T_old"]); new("ClearInstalled", {"table": "T_new"})
    u = first(f"SELECT uid FROM {t} LIMIT 1")
    old("UpdateInstalled", ["T_old", u]); new("UpdateInstalled", {"table": "T_new", "uid": u})
    check(f"Clear/UpdateInstalled {t}", rows(QSqlQuery("SELECT uid, installed FROM T_old ORDER BY uid", db)), rows(QSqlQuery("SELECT uid, installed FROM T_new ORDER BY uid", db)))
print(f"\n{total - fails}/{total} identical")
