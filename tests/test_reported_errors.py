"""Errors from the app's own error log (sent by the user), each done again here the way it happened: a graph dragged in a
list (Qt wrote the graph out and failed on its functions), 'Combine into one figure…' pressed (the button gave False as
the layout), File > Add data files / an Add button (the button's 'checked' given as files), files added while the
project remembered had been deleted. All data is synthetic.  Run:  python tests/test_reported_errors.py"""
import os, sys, tempfile, time, warnings, copy, pickle
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); os.environ["OPS_NO_OPEN"] = "1"
TMP = Path(tempfile.mkdtemp()); os.environ["OPS_SETTINGS_FILE"] = str(TMP / "settings_modern.json"); os.environ["OPS_PRIVATE_DIR"] = str(TMP / "private")
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "origin_plot_app")); warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
N = [0, 0]
def check(name, cond, info=""):
    N[0 if cond else 1] += 1; print(("PASS  " if cond else "FAIL  ") + name + (f"   [{info}]" if info != "" else ""))
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMessageBox, QListWidget, QListWidgetItem, QFileDialog
app = QApplication.instance() or QApplication(sys.argv)
import smart_plots as sp, workspace_qt as W, workspace_projects as WP
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

def pump(cond=lambda: False, timeout=.3):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        if cond(): return True
        time.sleep(.005)
    return cond()

# ------------------------------------------------------------------ a graph carried by Qt (drag in a list)
x = np.linspace(5, 70, 600)
xrd = TMP / "xrd_sample.csv"; pd.DataFrame({"2theta (deg)": x, "Intensity (counts)": 100 + 900 * np.exp(-(x - 29) ** 2 / 0.5)}).to_csv(xrd, index=False)
items, _l = sp.load_file(str(xrd))
it = items[0]; it.build({}, None)
check("the graph holds a function that cannot be written out (the cause of the error)", callable(it.det.get("t")))
back = pickle.loads(pickle.dumps(it))
check("written out and read back (what Qt does on a drag), it is the same open graph, not a copy", back is it)
c1, c2 = copy.copy(it), copy.deepcopy(it)
check("copy.copy and copy.deepcopy still make real copies", c1 is not it and c2 is not it and c1.det is it.det and c2.det is not it.det and c2.title == it.title)
comb = sp.Combined.__new__(sp.Combined); comb.members = [it]
try: ok_ = pickle.loads(pickle.dumps(comb)) is comb
except Exception as e: ok_ = False; print(e)
check("a combined graph too", ok_)
lw = QListWidget(); li = QListWidgetItem("graph"); li.setData(Qt.UserRole, it); lw.addItem(li)
try: md = lw.mimeData([li]); ok_ = md is not None
except Exception as e: ok_ = False; print(e)
check("a list holding a graph can start a drag (Qt writes the item out)", ok_)
check("no error is left behind for the next drawing", pump(timeout=.1) is False)

# ------------------------------------------------------------------ the window
w = W.Workspace([]); w.resize(1500, 950); w.show(); pump()
sh = w.pages.widget(6); asked = []
real_open = QFileDialog.getOpenFileNames
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (asked.append(1), ([], ""))[1])
try:
    act = next(a for a in w.file_btn.menu().actions() if a.text().split("\t")[0].startswith("Add data files"))
    act.trigger(); pump()
    check("File > Add data files asks for the files (before, its 'checked' was taken for the files and nothing happened)", asked == [1], asked)
    asked.clear()
    try: w.add_files(False); ok_ = True
    except TypeError as e: ok_ = False; print(e)
    check("an Add button that gives its 'checked' does not fail ('takes 0 positional arguments but 1 was given')", ok_ and asked == [1], asked)
finally:
    QFileDialog.getOpenFileNames = real_open

slug = WP.create("Gone project", []); w.workbench.active_project = slug; WP.delete(slug) if hasattr(WP, "delete") else None
gone = WP.get(slug) is None
xy = TMP / "plain_xy.csv"; pd.DataFrame({"x": np.arange(20.0), "y": np.arange(20.0) ** 2}).to_csv(xy, index=False)
try: w.templates_page.add_files([str(xy)]); ok_ = True
except TypeError as e: ok_ = False; print(e)
pump(lambda: w.thread is None, 30); pump()
check("files added while the remembered project had been deleted: no error ('NoneType' object is not subscriptable)", gone and ok_, (gone, ok_))

pg = w.templates_page; said = []
real_nothing = pg._nothing; pg._nothing = lambda *a, **k: said.append(a)
try:
    try: r_ = pg.combine(False); ok_ = True
    except TypeError as e: ok_ = False; print(e)
finally:
    pg._nothing = real_nothing
check("'Combine into one figure…' pressed: the button's False is not taken for a layout ('cannot unpack non-iterable bool')", ok_)

print(f"\n{N[0]} passed, {N[1]} failed"); sys.exit(1 if N[1] else 0)
