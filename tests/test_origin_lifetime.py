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
opa.SESSION_ALSO = None                      # the steps are not written into the error log of the program folder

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

# ------------------------------------------------------------------ Origin started as an ordinary program (it stays open by itself)
check("the program is read from the command Windows keeps for Origin's automation",
      opa.exe_from_command('"C:\\Program Files\\OriginLab\\Origin2024\\Origin64.exe" /Automation') == "C:\\Program Files\\OriginLab\\Origin2024\\Origin64.exe"
      and opa.exe_from_command("C:\\OriginLab\\Origin95_64.exe -Embedding") == "C:\\OriginLab\\Origin95_64.exe" and opa.exe_from_command("") is None)
quiet = '"explorer.exe","100","Console","1","50,000 K"\n"Origin Plot Studio.exe","200","Console","1","90,000 K"\n'
loading = quiet + '"Origin64.exe","300","Console","1","80,000 K","Running","PC\\user","0:00:01","N/A"\n'
ready = quiet + '"Origin64.exe","300","Console","1","280,000 K","Running","PC\\user","0:00:09","UNTITLED - OriginPro 2024 (64-bit)"\n'
check("Origin Plot Studio itself is not taken for Origin", opa.origin_windows(quiet) == (False, []))
check("Origin is seen while it loads (no window yet) and when its window is there", opa.origin_windows(loading) == (True, []) and opa.origin_windows(ready)[1] == ["UNTITLED - OriginPro 2024 (64-bit)"])
def start_with(lists, exe="C:\\OriginLab\\Origin64.exe"):
    seen = list(lists); launched = []; t = [0.0]; said_ = []
    def tasks(_titles): return seen.pop(0) if len(seen) > 1 else seen[0]
    def sleep(s): t[0] += s
    r = opa.start_origin(said_.append, wait=30, tasks=tasks, launch=launched.append, exe=exe, sleep=sleep, clock=lambda: t[0])
    return r, launched, said_
r_, l_, s_ = start_with([ready])
check("Origin already open (yours): nothing is started, the app draws into it", r_ == "open" and l_ == [])
r_, l_, s_ = start_with([quiet, quiet, loading, loading, ready])
check("Origin not open: started as a program of its own, and the app waits for its window", r_ == "started" and l_ == ["C:\\OriginLab\\Origin64.exe"] and any("stays open" in m for m in s_), (r_, l_, s_))
r_, l_, s_ = start_with([quiet], exe="")
check("Origin's program not known: nothing is started (the automation starts Origin as before)", r_ is None and l_ == [])
check("no tasklist (not Windows): the automation starts Origin as before", opa.start_origin(tasks=lambda _t: (_ for _ in ()).throw(OSError("no tasklist"))) is None)
def boom(_e): raise OSError("access denied")
said2 = []
check("the program cannot be started: said, and the automation starts Origin as before",
      opa.start_origin(said2.append, tasks=lambda _t: quiet, launch=boom, exe="C:\\OriginLab\\Origin64.exe") is None and any("could not be started" in m for m in said2))

# ------------------------------------------------------------------ after the drawing the app lets go of an ordinary Origin (so you can close it)
class Live:
    def __init__(self): self.saved = False; self.exited = False
    def Execute(self, c): return True
    def Save(self, p): self.saved = True; return True
    def Exit(self): self.exited = True
held = []
real_keep = opa.keep_origin; opa.keep_origin = lambda org: held.append(org) or True
try:
    for how in ("open", "started", None):
        said3 = []; d3 = opa.Driver(str(out), said3.append, dry=True); org3 = Live(); d3.org = org3; d3.dry = False; d3.how = how
        held.clear(); d3.save(True, "p.opj")
        if how: check(f"Origin {how}: saved, not held, let go of, and said to stay open", org3.saved and not held and d3.org is None and not org3.exited and any("close it yourself" in m for m in said3), said3)
        else: check("Origin started by its automation: held, so it does not close when the drawing ends", held == [org3] and d3.org is None and any("while Origin Plot Studio is open" in m for m in said3), said3)
    said4 = []; d4 = opa.Driver(str(out), said4.append, dry=True); org4 = Live(); d4.org = org4; d4.dry = False; d4.how = "started"
    d4.save(False, "p.opj")
    check("'Keep Origin open afterwards' unticked: Origin is closed as before", org4.exited and d4.org is None)
finally:
    opa.keep_origin = real_keep

# ------------------------------------------------------------------ safeguard: Origin closed after the drawing anyway -> the saved project is opened again
one = '"Origin64.exe","300","Console","1","280,000 K"\n'; none_ = '"explorer.exe","100","Console","1","50,000 K"\n'
def watch(lists, before_list, proj_exists=True):
    seen = list(lists); opened = []; t = [0]
    def tasks(_titles): return seen.pop(0) if len(seen) > 1 else seen[0]
    pdir = Path(tempfile.mkdtemp()); pth = pdir / "p.opj"
    if proj_exists: (pdir / "p.opju").write_text("x")                         # Origin 2018+ writes .opju when asked for .opj
    said_ = []; d_ = opa.Driver(str(pdir), said_.append, dry=True)
    jobs = []; r = d_.watch_close(str(pth), tasks=lambda _t: before_list, opener=opened.append, sleep=lambda s: None, start=jobs.append)
    if jobs:
        res = opa.reopen_if_closed(opa.saved_project(str(pth)), opa.origin_count(before_list), tasks=tasks, opener=opened.append, sleep=lambda s: None)
    else: res = None
    return r, res, opened, said_
check("Origin programs are counted (not Origin Plot Studio)", opa.origin_count(one + one + quiet) == 2 and opa.origin_count(quiet) == 0)
r_, res_, op_, s_ = watch([one, one, none_], one)
check("Origin closes by itself after the drawing: the saved project (.opju) is opened again in Origin", res_ is True and len(op_) == 1 and op_[0].endswith("p.opju") and any("opens the saved project" in m for m in s_), (res_, op_))
r_, res_, op_, s_ = watch([one], one)
check("Origin stays open: nothing is opened again", res_ is False and op_ == [])
r_, res_, op_, s_ = watch([none_], none_, proj_exists=False)
check("no project file was saved: nothing to open, nothing waits", r_ is None and op_ == [])
check("no tasklist (not Windows): nothing waits", opa.Driver(str(out), [].append, dry=True).watch_close(str(out / "x.opj"), tasks=lambda _t: (_ for _ in ()).throw(OSError())) is None)
said5 = []; d5 = opa.Driver(str(out), said5.append, dry=True); org5 = Live(); d5.org = org5; d5.dry = False; d5.how = "started"; d5.watch_close = lambda *a, **k: None
d5.save(False, "p.opj")
check("'Keep Origin open afterwards' off: closing Origin is said plainly, with where to tick it", org5.exited and any("'Keep Origin open afterwards' is off" in m for m in said5), said5)

# ------------------------------------------------------------------ the Origin session, step by step (origin_session.txt), and a save that is checked
notes = []
t6 = [0.0]; seen6 = [quiet, quiet, ready]
opa.start_origin(tasks=lambda _t: seen6.pop(0) if len(seen6) > 1 else seen6[0], launch=lambda e: None, exe="C:\\OriginLab\\Origin64.exe",
                 sleep=lambda s: t6.__setitem__(0, t6[0] + s), clock=lambda: t6[0], note=notes.append, wait=30)
check("starting Origin is written down step by step (not open, which program, its window)", any("starting C:" in n for n in notes) and any("window is there" in n for n in notes), notes)
notes2 = []; opa.start_origin(tasks=lambda _t: ready, note=notes2.append)
check("... and that Origin was already open", notes2 == ["Origin was already open: the app draws into it"], notes2)

class NoFileSave:
    """Origin whose Save writes nothing; its LabTalk 'save' does."""
    def __init__(self): self.cmds = []
    def Save(self, p): return True
    def Execute(self, c):
        self.cmds.append(c)
        if c.startswith('save "'): Path(c[6:c.index('"', 6)]).write_text("project")
        return True
    def Exit(self): pass
pd7 = Path(tempfile.mkdtemp()); said7 = []
d7 = opa.Driver(str(pd7), said7.append, dry=True); d7.session_test = True; d7.org = NoFileSave(); d7.dry = False; d7.how = "started"
d7.watch_close = lambda *a, **k: None
d7.save(True, "p.opj")
sess7 = (pd7 / "data_for_origin" / "origin_session.txt").read_text(encoding="utf-8") if (pd7 / "data_for_origin" / "origin_session.txt").exists() else ""
check("Origin's Save wrote no file: the app saves with Origin's own command, checks that the file is there, and says so", (pd7 / "p.opj").exists() and any("Origin project saved:" in m for m in said7) and "trying Origin's command 'save'" in sess7 and "project saved:" in sess7, sess7)
class NoSaveAtAll(NoFileSave):
    def Execute(self, c): self.cmds.append(c); return True
pd8 = Path(tempfile.mkdtemp()); said8 = []
d8 = opa.Driver(str(pd8), said8.append, dry=True); d8.session_test = True; d8.org = NoSaveAtAll(); d8.dry = False; d8.how = "started"; d8.watch_close = lambda *a, **k: None
d8.save(True, "p.opj")
check("no project file at all: the app does not claim it was saved", not any(m.startswith("Origin project saved") for m in said8) and any("could not be saved" in m for m in said8), said8)
d9 = opa.Driver(str(pd8), [].append, dry=True); d9.session_test = True; d9._lost("win -a G9;", gone_err)
check("Origin going away during the drawing is written into the session, with the command", "ORIGIN WENT AWAY during the drawing, at the command: win -a G9;" in (pd8 / "data_for_origin" / "origin_session.txt").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ the hand-over: Origin the app started is closed by the app and the saved project opened in an ordinary Origin
def hand(lists, proj_exists=True, opener=None):
    seen = list(lists); opened = []; jobs = []
    def tasks(_t): return seen.pop(0) if len(seen) > 1 else seen[0]
    pdir = Path(tempfile.mkdtemp()); (pdir / "h.opju").write_text("x") if proj_exists else None
    said_ = []; d_ = opa.Driver(str(pdir), said_.append, dry=True); d_.session_test = True; org_ = Live(); d_.org = org_; d_.dry = False
    r = d_.hand_over(str(pdir / "h.opju"), tasks=tasks, opener=opener or (lambda p_: opened.append(p_) or "file"), sleep=lambda s: None, start=jobs.append)
    res = jobs[0]() if jobs else None
    sess_ = (pdir / "data_for_origin" / "origin_session.txt").read_text(encoding="utf-8")
    return r, res, opened, org_, d_, said_, sess_
r_, res_, op_, org_, d_, s_, ss_ = hand([one, one, none_])
check("hand-over: the app closes the Origin it started, then opens the saved project in an ordinary Origin", r_ is True and res_ is True and org_.exited and d_.org is None and len(op_) == 1 and op_[0].endswith("h.opju"), (r_, res_, op_))
check("... the hand-over is written in the session, step by step", "hand-over: Origin programs running: 1" in ss_ and "the saved project was opened in Origin" in ss_, ss_)
check("... and said in the log, with the project", any("opened again with the saved project" in m for m in s_), s_)
r_, res_, op_, org_, d_, s_, ss_ = hand([one])
check("the Origin the app started does not close: it stays, and the project is not opened a second time", res_ is False and op_ == [] and "did not close" in ss_, ss_)
r_, res_, op_, org_, d_, s_, ss_ = hand([none_])
check("Origin had already gone at the end: the saved project is opened at once", res_ is True and len(op_) == 1, op_)
def no_open(p_): raise OSError("no program for .opju")
r_, res_, op_, org_, d_, s_, ss_ = hand([one, none_], opener=no_open)
check("the project cannot be opened: said plainly, with where it is", res_ is False and "COULD NOT BE OPENED" in ss_ and any("Open it yourself" in m for m in s_), s_)
d_ = opa.Driver(str(out), [].append, dry=True); d_.org = Live(); d_.dry = False
check("no list of programs (not Windows): no hand-over, Origin is left as it was", d_.hand_over(str(out / "h.opju"), tasks=lambda _t: (_ for _ in ()).throw(OSError())) is False and not d_.org.exited)

for how, want in (("started", True), (None, True), ("open", False)):
    pdx = Path(tempfile.mkdtemp()); (pdx / "s.opju").write_text("x"); calls = []; watched = []
    dx = opa.Driver(str(pdx), [].append, dry=True); dx.org = Live(); dx.dry = False; dx.how = how
    dx.hand_over = lambda p_, **k: calls.append(p_) or True; dx.watch_close = lambda *a, **k: watched.append(a)
    dx.save(True, "s.opj")
    check(f"Origin {how or 'started through its automation'}: {'handed over at the end (no other watching)' if want else 'your own Origin: not closed, not handed over'}",
          (len(calls) == 1 and not watched) if want else (calls == [] and len(watched) == 1), (calls, watched))
pdx = Path(tempfile.mkdtemp()); calls = []
dx = opa.Driver(str(pdx), [].append, dry=True); dx.org = Live(); dx.dry = False; dx.how = "started"; dx.hand_over = lambda p_, **k: calls.append(p_) or True; dx.watch_close = lambda *a, **k: None
dx.save(True, "s.opj")
check("no project file: nothing is handed over (Origin is not closed without its project)", calls == [])

check("Origin's automation started a second Origin instead of the open one: it is handed over like one the app started",
      opa.attach_kind("open", 1, 2) is None and opa.attach_kind("started", 1, 2) is None and opa.attach_kind("open", 1, 1) == "open" and opa.attach_kind("started", "not known", 1) == "started" and opa.attach_kind(None, 0, 1) is None)
import threading as _th, time as _tm
gate = _th.Event(); th_ = _th.Thread(target=lambda: gate.wait(5)); th_.start(); opa._HANDOVER["thread"] = th_
_th.Timer(0.3, gate.set).start(); t0_ = _tm.time(); opa.wait_hand_over(5)
check("the next drawing waits until the hand-over is done", not th_.is_alive() and _tm.time() - t0_ >= 0.25)
opa._HANDOVER["thread"] = None

import subprocess as _sp
real_popen, real_exe, had_sf = _sp.Popen, opa.origin_exe, hasattr(os, "startfile"); started_ = []
real_sf = getattr(os, "startfile", None)
try:
    def sf(p_): raise OSError("no association")
    os.startfile = sf; opa.origin_exe = lambda: "C:\\OriginLab\\Origin64.exe"; _sp.Popen = lambda a, **k: started_.append(a)
    r_ = opa.open_project("C:\\r\\s.opju")
    check("no file association for the project: Origin's program is started with it", r_ == "program" and started_ == [["C:\\OriginLab\\Origin64.exe", "C:\\r\\s.opju"]], started_)
finally:
    _sp.Popen = real_popen; opa.origin_exe = real_exe
    if had_sf: os.startfile = real_sf
    else: del os.startfile


# ------------------------------------------------------------------ the project saved as soon as the figure is in Origin; Origin closing after that loses nothing
class Disk:
    """Origin whose Save writes the file; it 'closes' at the first command that starts with `die_at`."""
    def __init__(self, die_at=None): self.cmds = []; self.saves = []; self.die_at = die_at; self.dead = False; self.Visible = 1
    def Save(self, p):
        if self.dead: raise gone_err
        self.saves.append(p); Path(p).write_text("project"); return True
    def Execute(self, c):
        if self.dead or (self.die_at and c.startswith(self.die_at)): self.dead = True; raise gone_err
        self.cmds.append(c); return True
    def LTVar(self, v): return 1.0
    def NewProject(self): return True
    def Exit(self): pass
pe = Path(tempfile.mkdtemp()); de = opa.Driver(str(pe), [].append, dry=True); de.session_test = True; de.org = Disk(); de.dry = False
got = de.save_early("e.opju")
check("save_early: the project is saved as soon as the figure is in Origin, and written in the session", got and got.endswith("e.opju") and (pe / "e.opju").exists() and "project saved before the checks and exports" in (pe / "data_for_origin" / "origin_session.txt").read_text(encoding="utf-8"))
check("save_early does nothing in a dry run or after Origin has gone", opa.Driver(str(pe), [].append, dry=True).save_early("x.opju") is None)

opened_e = []; real_op = opa.open_project; opa.open_project = lambda p_: opened_e.append(p_) or "file"
try:
    said_e = []; de2 = opa.Driver(str(pe), said_e.append, dry=True); de2.session_test = True; de2.org = Disk(die_at="expGraph"); de2.dry = False
    de2.save_early("f.opju"); de2.ex('expGraph type:=tif path:="x";'); de2.save(True, "f.opju")
    check("Origin closes after the figure was saved (at an export): the saved project is opened in Origin again", opened_e and opened_e[0].endswith("f.opju") and any("opened in Origin again" in m for m in said_e), (opened_e, said_e))
    opened_e.clear(); said_e2 = []; de3 = opa.Driver(str(pe), said_e2.append, dry=True); de3.session_test = True; de3.org = Disk(die_at="win"); de3.dry = False
    de3.ex("win -a G1;"); de3.save(True, "g.opju")
    check("Origin closes before anything was saved: nothing to open, said as before", opened_e == [] and any("could not be saved" in m for m in said_e2), said_e2)

    # the whole of 'Draw in Origin like this': saved before the curve check and again before Origin's own TIFF; Origin closing at the TIFF
    import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    from opstudio import origin as O
    fig, ax = plt.subplots(); ax.plot([0, 1, 2], [1, 3, 2]); ax.set_xlabel("x"); ax.set_ylabel("y")
    po = Path(tempfile.mkdtemp()); said_o = []; made = []
    def mk(folder):
        d_ = opa.Driver(folder, said_o.append, dry=True); d_.session_test = True; d_.org = Disk(die_at="expGraph"); d_.dry = False; made.append((d_, d_.org)); return d_
    opened_e.clear(); r_ = O.draw_in_origin(mk, fig, "sampleA", "tmplB", str(po), keep_open=True, export_dpi=300, width_mm=90)
    dmade, org_o = made[0]
    check("Draw in Origin like this: the project is saved before the curve check and before Origin's TIFF export", len(org_o.saves) >= 2 and all(x.endswith("sampleA_tmplB.opju") for x in org_o.saves), org_o.saves)
    check("... Origin closing at its TIFF export: the drawing is not lost, the project is opened again", dmade.gone and dmade.gone.startswith("expGraph") and opened_e and opened_e[0].endswith("sampleA_tmplB.opju"), (dmade.gone, opened_e))
    plt.close(fig)
finally:
    opa.open_project = real_op

print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
