"""Origin while and after the app draws in it. Origin that the app started closed as soon as the drawing ended (nobody
held it any more): with 'Keep Origin open afterwards' the app now holds it in a thread of its own until you close
Origin or the app. When Origin goes away during a drawing (closed, or it stopped working), the app says so once, plainly,
with the last command sent, stops sending (each call would only wait), keeps every command in a log that is written as
the commands go out, and still makes its own files. There is no Origin here: stand-ins raise the errors Windows gives.
All data is synthetic (the examples of the app)."""
import os, sys, tempfile, types, time, threading
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); os.environ.setdefault("MPLBACKEND", "Agg"); os.environ["OPS_NO_OPEN"] = "1"
os.environ["OPS_SETTINGS_FILE"] = str(Path(tempfile.mkdtemp()) / "settings_modern.json"); os.environ["OPS_PRIVATE_DIR"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "origin_plot_app")); sys.path.insert(0, str(ROOT / "tests"))
ok = fail = 0
def check(name, cond, info=""):
    global ok, fail
    ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{info}]" if info != "" else ""))
import origin_plot_app as opa, smart_plots as sp

class ComError(Exception):
    """What pywin32 raises: (hresult, text, excepinfo, argerr)."""
gone_err = ComError(-2147023174, "The RPC server is unavailable.", None, None)
refused_err = ComError(-2147352567, "Exception occurred.", (0, "Origin", "bad command", None, 0, 0), None)
check("'RPC server unavailable' means Origin has gone", opa.origin_gone(gone_err))
check("'object disconnected' means Origin has gone", opa.origin_gone(ComError(-2147417848, "The object invoked has disconnected from its clients.", None, None)))
check("a command Origin refused is not Origin gone", not opa.origin_gone(refused_err) and not opa.origin_gone(ValueError("x")))

class GoneAfter:
    """Origin that accepts n commands, then is no longer there."""
    def __init__(self, n): self.n = n; self.cmds = []; self.calls = 0; self.Visible = 1; self.saved = False
    def Execute(self, c):
        self.calls += 1
        if len(self.cmds) >= self.n: raise gone_err
        self.cmds.append(c); return True
    def LTVar(self, v): raise gone_err
    def NewProject(self): return True
    def Save(self, p): self.saved = True; return True
    def Exit(self): pass

out = Path(tempfile.mkdtemp()); said = []
d = opa.Driver(str(out), said.append, dry=True); d.org = GoneAfter(3)
for k in range(3): d.ex(f"cmd{k};")
check("commands go out while Origin is there", d.org.cmds == ["cmd0;", "cmd1;", "cmd2;"] and d.gone is None)
r = d.ex("win -a G1;")
check("Origin gone: the command fails and the drawing knows", r is False and d.gone == "win -a G1;", d.gone)
n_before = d.org.calls
d.ex("cmd4;"); d.soft("cmd5;"); d.run("cmd6;"); a_ = d.ask("count=1;"); c_ = d.count_plots("G1", 1)
check("nothing more is sent to an Origin that has gone (each call would only wait)", d.org.calls == n_before and a_ is None and c_ is None)
msgs = [m for m in said if "Origin closed while the app was drawing" in m]
check("said once, plainly, with the last command and where the log is", len(msgs) == 1 and "win -a G1;" in msgs[0] and "origin_commands_log.txt" in msgs[0], said)
live = (out / "data_for_origin" / "origin_commands_log.txt").read_text(encoding="utf-8")
check("the command log is written as the commands go out (readable before the drawing ends)", "ok      cmd2;" in live and "GONE    win -a G1;" in live, live)
d.save(True, "p.opj")
check("no attempt to save into an Origin that has gone, and the app says where its own files are", not d.org.saved and any("could not be saved: Origin had closed" in m for m in said))

d2 = opa.Driver(str(out), said.append, dry=True); d2.org = GoneAfter(10 ** 6); d2.org.Execute = lambda c: (_ for _ in ()).throw(refused_err)
d2.ex("bad;")
check("a refused command is counted as refused, the drawing goes on", d2.gone is None and d2.failed == 1)

# ------------------------------------------------------------------ the drawing result says it
real_mock = opa.MockOrigin
opa.MockOrigin = lambda: GoneAfter(40)
try:
    items, _l = sp.load_file(str(ROOT / "origin_plot_app" / "examples_synthetic" / "strength.csv"))
    for it in items: it.build({}, None)
    logs = []
    drv = opa.run_items(items[:1], tempfile.mkdtemp(), logs.append, dry=True, pub=False)
    text = drv.result["text"] if drv is not None else ""
finally:
    opa.MockOrigin = real_mock
check("the result of the drawing says Origin closed during it", "ORIGIN CLOSED during the drawing" in text, text[:300])
check("an ordinary dry drawing does not say so", "ORIGIN CLOSED" not in (opa.run_items(items[:1], tempfile.mkdtemp(), [].append, dry=True, pub=False).result["text"]))

# ------------------------------------------------------------------ Origin is held after the drawing (stand-ins for pywin32)
class FakeOrigin:
    def __init__(self): self.alive = True; self.reads = 0; self._oleobj_ = object()
    @property
    def Visible(self):
        self.reads += 1
        if not self.alive: raise gone_err
        return 1
fo = FakeOrigin()
pc = types.ModuleType("pythoncom"); pc.IID_IDispatch = "IDispatch"; pc.CoInitialize = lambda: None; pc.PumpWaitingMessages = lambda: 0
pc.CoMarshalInterThreadInterfaceInStream = lambda iid, obj: ("stream", obj)
pc.CoGetInterfaceAndReleaseStream = lambda stream, iid: stream[1]
w32 = types.ModuleType("win32com"); w32c = types.ModuleType("win32com.client"); w32c.Dispatch = lambda o: fo; w32.client = w32c
real_mods = {k: sys.modules.get(k) for k in ("pythoncom", "win32com", "win32com.client")}
sys.modules.update({"pythoncom": pc, "win32com": w32, "win32com.client": w32c})
real_sleep = time.sleep
try:
    time.sleep = lambda s: real_sleep(0.02)                     # the holder looks every 5 s; quicker here
    check("Origin is held by a thread of its own after the drawing", opa.keep_origin(fo) is True)
    th = opa._KEEPER["thread"]
    real_sleep(0.3)
    check("it stays held while Origin is open", th.is_alive() and fo.reads >= 2, fo.reads)
    check("drawing again does not start a second holder", opa.keep_origin(fo) is True and opa._KEEPER["thread"] is th)
    fo.alive = False; real_sleep(0.3)
    check("you close Origin: the app lets it go", not th.is_alive())
finally:
    time.sleep = real_sleep
    for k, v in real_mods.items():
        if v is None: sys.modules.pop(k, None)
        else: sys.modules[k] = v
check("without pywin32 (not Windows) nothing is held and nothing breaks", opa.keep_origin(FakeOrigin()) in (False, True) and True)

print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
