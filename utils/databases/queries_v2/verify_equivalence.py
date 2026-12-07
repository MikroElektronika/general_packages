# Compares the old (Selected* tables, %N text) queries with the bound-parameter ones on a copy of necto_db.db.
# Usage: python3 -I verify_equivalence.py <necto_db.db copy> <old queries dir> <new queries dir>
# Needs PySide6 (same Qt SQLite driver NECTO uses). It creates and drops Selected* tables in the db: use a copy.
import sys, re, json, itertools
from PySide6.QtCore import QCoreApplication
from PySide6.QtSql import QSqlDatabase, QSqlQuery
OLD, NEW = sys.argv[2], sys.argv[3]
app = QCoreApplication(sys.argv)
db = QSqlDatabase.addDatabase("QSQLITE"); db.setDatabaseName(sys.argv[1]); db.open()

def rows(q):
    out = []; rec = q.record()
    while q.next(): out.append(tuple(str(q.value(i)) for i in range(rec.count())))
    return out
def old(name, args):
    sql = open(f"{OLD}/{name}.sql").read()
    sql = re.sub(r"%([0-9]+)", lambda m: args[int(m.group(1))-1] if 0 < int(m.group(1)) <= len(args) else m.group(0), sql)
    q = QSqlQuery(db); ok = q.exec(sql)
    if not ok: return "ERR " + q.lastError().text()
    return rows(q)
def new(name, params):
    q = QSqlQuery(db)
    if not q.prepare(open(f"{NEW}/{name}.sql").read()): return "PREP " + q.lastError().text()
    for k, v in params.items(): q.bindValue(":" + k, v)
    if not q.exec(): return "ERR " + q.lastError().text()
    return rows(q)
def select(compiler, sdk, board, device):
    for t, base, uid in [("SelectedCompiler","Compilers",compiler),("SelectedSDK","SDKs",sdk),("SelectedBoard","Boards",board),("SelectedDevice","Devices",device)]:
        q = QSqlQuery(db); q.exec(f"DROP TABLE IF EXISTS {t}"); q.exec(f"CREATE TABLE {t} AS SELECT * FROM {base} WHERE uid == '{uid}'")
def sqlin(lst): return ",".join(f"'{v}'" for v in lst) if lst else "''"
def flag(lst): return "1" if lst else "0"

def first(sql):
    q = QSqlQuery(db); q.exec(sql); return q.value(0) if q.next() else ""
xc8 = first("SELECT uid FROM Compilers WHERE uid='mchp_xc8'")
pic_dev = first("SELECT device_uid FROM BoardToDevice btd JOIN CompilerToDevice c USING(device_uid) WHERE btd.board_uid='EASYPIC_V8' AND c.compiler_uid='mchp_xc8' LIMIT 1")
tft_dev = first("SELECT uid FROM Devices WHERE tft_socket=1 LIMIT 1")
card_board = "FUSION_FOR_ARM_V8"
card_dev = first(f"SELECT device_uid FROM BoardToDevice WHERE board_uid='{card_board}' LIMIT 1")
scen = [
  ("gcc_arm_none_eabi", "mikrosdk_v2111", card_board, card_dev),
  ("gcc_arm_none_eabi", "mikrosdk_v2111", "MIKROMEDIA_3_FOR_STM32F4_CAPACITIVE", first("SELECT soldered_device FROM Boards WHERE uid='MIKROMEDIA_3_FOR_STM32F4_CAPACITIVE'")),
  (xc8, "mikrosdk_v2111", "EASYPIC_V8", pic_dev),
  ("gcc_arm_none_eabi", "mikroc.legacy.arm-6.2.0", "EASYMX_PRO_V7_FOR_STM32_MCUCARD_WITH_STM32F407VGT6", "STM32F407VGT6"),
  ("gcc_arm_none_eabi", "mikrosdk_v2111", "FUSION_FOR_STM32_V8", tft_dev),
  ("", "", "", ""),
]
searches = ["", "STM32", "click"]
fails = 0; total = 0
def check(label, o, n):
    global fails, total; total += 1
    if o != n:
        fails += 1
        oi = o if isinstance(o, str) else f"{len(o)} rows"; ni = n if isinstance(n, str) else f"{len(n)} rows"
        extra = ""
        if not isinstance(o,str) and not isinstance(n,str):
            extra = f" only_old={[r[:1] for r in o if r not in n][:3]} only_new={[r[:1] for r in n if r not in o][:3]}"
        print(f"DIFF {label}: old={oi} new={ni}{extra}")
for comp, sdk, board, dev in scen:
    select(comp, sdk, board, dev)
    ctx = dict(compiler_uid=comp, sdk_uid=sdk, board_uid=board, device_uid=dev)
    tag = f"[{comp}|{sdk}|{board}|{dev}]"
    check(f"SDK {tag}", old("SDK", []), new("SDK", ctx))
    check(f"DebuggerToDevice {tag}", old("DebuggerToDevice", []), new("DebuggerToDevice", ctx))
    check(f"SolderedDevice {tag}", old("SolderedDevice", []), new("SolderedDevice", ctx))
    check(f"BoardSocket {tag}", old("SelectedBoardSocket", []), new("BoardSocket", ctx))
    check(f"DisplaySocketType {tag}", old("DisplaySocketType", []), new("DisplaySocketType", ctx))
    check(f"BuiltInDisplay {tag}", old("BuiltInDisplay", []), new("BuiltInDisplay", ctx))
    for s in searches:
        for bm in ("0", "1"):
            check(f"Board s={s} bm={bm} {tag}", old("Board", [s, bm]), new("Board", {**ctx, "search": s, "bare_metal": bm}))
            check(f"McuCards s={s} bm={bm} {tag}", old("McuCards", [s, bm]), new("McuCards", {**ctx, "search": s, "bare_metal": bm}))
            check(f"CustomBoardDevices s={s} bm={bm} {tag}", old("CustomBoardDevices", ["", s, bm]), new("CustomBoardDevices", {**ctx, "package_filter": "", "search": s, "bare_metal": bm}))
            for sup in ([], ["Fusion for ARM v8", "EasyPIC v8"]):
                check(f"BoardByDeviceSupported s={s} bm={bm} sup={len(sup)} {tag}",
                      old("BoardByDeviceSupported", [s, dev, bm, flag(sup), sqlin(sup)]),
                      new("BoardByDeviceSupported", {**ctx, "search": s, "bare_metal": bm, "supported_boards": json.dumps(sup)}))
        check(f"Programmer s={s} {tag}", old("Programmer", [s]), new("Programmer", {**ctx, "search": s}))
        for pt in ("", "DIP"):
            check(f"DevicesConfig pt={pt} s={s} {tag}", old("DevicesConfig", [pt, s]), new("DevicesConfig", {**ctx, "package_type": pt, "search": s}))
        for sock in ("TFT_SOCKET", "NO_DISPLAY", "BUILT_IN_DISPLAY"):
            check(f"DisplaySocket sock={sock} s={s} {tag}", old("DisplaySocket", [s, sock]), new("DisplaySocket", {**ctx, "search": s, "socket_type": sock}))
        for c in (comp, ""):
            check(f"CustomBoardDevicesCompiler c={c} s={s} {tag}", old("CustomBoardDevicesCompiler", ["", c, s]), new("CustomBoardDevicesCompiler", {**ctx, "compiler_uid": c, "package_filter": "", "search": s}))
            check(f"CustomBoardDevicesFromEdit c={c} s={s} {tag}", old("CustomBoardDevicesFromEdit", ["", c, s]), new("CustomBoardDevicesFromEdit", {**ctx, "compiler_uid": c, "package_filter": "", "search": s}))
        for sup in ([], ["Fusion for ARM v8", "EasyPIC v8"]):
            check(f"BoardsFallbackSupported s={s} sup={len(sup)} {tag}", old("BoardsFallbackSupported", [s, flag(sup), sqlin(sup)]), new("BoardsFallbackSupported", {**ctx, "search": s, "supported_boards": json.dumps(sup)}))
            for ven, cat, ds, mb in [([], [], [], None), (["MIKROE"], [], [], None), ([], ["Development Boards"], ["TFT_SOCKET"], (1, 5)), (["MIKROE", "ST"], [], [], (0, 2))]:
                mbf, mn, mx = ("1", str(mb[0]), str(mb[1])) if mb else ("0", "0", "0")
                check(f"BoardsFilteredSupported s={s} sup={len(sup)} v={ven} c={cat} d={ds} mb={mb} {tag}",
                      old("BoardsFilteredSupported", [s, sqlin(ven), sqlin(cat), sqlin(ds), flag(ven), flag(cat), flag(ds), mn, mx, mbf, flag(sup), sqlin(sup)]),
                      new("BoardsFilteredSupported", {**ctx, "search": s, "vendors": json.dumps(ven), "categories": json.dumps(cat), "display_sockets": json.dumps(ds), "mikrobus_filter": mbf, "mikrobus_min": mn, "mikrobus_max": mx, "supported_boards": json.dumps(sup)}))
                check(f"BoardByDeviceFilteredSupported s={s} sup={len(sup)} v={ven} c={cat} d={ds} mb={mb} {tag}",
                      old("BoardByDeviceFilteredSupported", [s, dev, "0", sqlin(ven), sqlin(cat), sqlin(ds), flag(ven), flag(cat), flag(ds), mn, mx, mbf, flag(sup), sqlin(sup)]),
                      new("BoardByDeviceFilteredSupported", {**ctx, "search": s, "bare_metal": "0", "vendors": json.dumps(ven), "categories": json.dumps(cat), "display_sockets": json.dumps(ds), "mikrobus_filter": mbf, "mikrobus_min": mn, "mikrobus_max": mx, "supported_boards": json.dumps(sup)}))
print(f"\n{total - fails}/{total} identical; xc8={xc8!r} pic_dev={pic_dev!r} tft_dev={tft_dev!r} card_dev={card_dev!r}")
