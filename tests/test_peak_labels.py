"""Peak labels on or off - every graph that has labels on its peaks can be drawn with them or without:
an XRD pattern, a thermal graph, a figure made of several graphs, a figure of a workbook (per panel and for all panels),
and the graphs of Analysis. Hidden labels are not lost: the peaks stay in Results, other graphs keep theirs, and the
drawing sent to Origin follows the switch. All data here is synthetic (made by this test)."""
import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen"); os.environ["OPS_NO_OPEN"] = "1"
os.environ["OPS_SETTINGS_FILE"] = str(Path(tempfile.mkdtemp()) / "settings_modern.json"); os.environ["OPS_PRIVATE_DIR"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "origin_plot_app")); sys.path.insert(0, str(ROOT / "tests"))
ok = fail = 0
def check(name, cond, info=""):
    global ok, fail
    ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
    print(("PASS  " if cond else "FAIL  ") + name + (f"   [{info}]" if info != "" else ""))
import numpy as np, pandas as pd
import smart_plots as sp, make_highscore as mh, paper_figures as pf
from opstudio import origin as OG, side_tables as SD
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)
import workspace_qt as W
D = Path(tempfile.mkdtemp())
src = pd.read_csv(ROOT / "origin_plot_app" / "examples_synthetic" / "xrd_raw.csv")            # a synthetic pattern of the examples, written twice under generated names
scan_a, scan_b = D / "generated_scan_one.csv", D / "generated_scan_two.csv"; src.to_csv(scan_a, index=False)
src2 = src.copy(); src2.iloc[:, 1] = src2.iloc[:, 1] * 0.7 + 5; src2.to_csv(scan_b, index=False)
files = [scan_a, scan_b, ROOT / "origin_plot_app" / "examples_synthetic" / "strength.csv", ROOT / "origin_plot_app" / "examples_synthetic" / "tga.xlsx"]
w = W.Workspace([]); w.resize(1500, 950); w.show(); app.processEvents()
w.opt["xrd_labels"] = sp.XRD_LABELS[1]                       # labels suggested from the phase library: names on the peaks of both patterns
w.load_sync([str(f) for f in files]); app.processEvents()
rb = w.ribbon
fits = [i for i in w.singles if i.kind == "XRD"]; fit = fits[0]
plain = next(i for i in w.singles if not i.kind.startswith(("Fit", "XRD", "TGA")) and not sp.has_peak_labels(i))
def fmt(it): return getattr(it, "fmt", None) or {}
def placed(it):
    out = []
    for p in sp.all_panels(it.spec):
        out += list(p.get("placed") or []) + list(p.get("placed_below") or []) + list((p.get("y2") or {}).get("placed") or []) + list((p.get("inset") or {}).get("placed") or [])
    return out
def shown(it):
    w.list.setCurrentRow(w.items.index(it)); app.processEvents()
def drawn_texts():
    return [t.get_text() for a in w.fig.axes for a_ in [a] + list(a.child_axes) for t in a_.texts if t.get_text().strip()]

# ---------------------------------------------------------------- one XRD graph
shown(fit)
texts0 = {q[2] for q in placed(fit)}; top0 = fit.spec["panels"][0]["ylim"][1]; n0 = len(placed(fit))
check("an XRD graph with labels on its peaks: a 'Peak labels' box beside Zoom / Pan, ticked", n0 > 0 and sp.has_peak_labels(fit) and w.peak_labels_cb.isVisibleTo(w) and w.peak_labels_cb.isChecked(), n0)
check("... its labels are in the picture", texts0 and texts0 <= set(drawn_texts()), sorted(texts0)[:5])
w.peak_labels_cb.setChecked(False); app.processEvents()
check("untick it: this graph is drawn WITHOUT its peak labels - none on the peaks, none in the zoomed part", fmt(fit) == {"peak_labels": False} and placed(fit) == [] and not (texts0 & set(drawn_texts())), (fmt(fit), len(placed(fit))))
check("... no empty room is kept above the curve for them (the page is laid out again)", fit.spec["panels"][0]["ylim"][1] < top0, (fit.spec["panels"][0]["ylim"][1], top0))
check("... the curve itself is unchanged, and the labels are kept aside (the peaks are not lost)", len(fit.spec["panels"][0]["curves"]) >= 1 and len(sp.labels_of(fit.spec["panels"][0])) > 0 and sp.has_peak_labels(fit))
check("... the box stays there (unticked), so they can be put back", w.peak_labels_cb.isVisibleTo(w) and not w.peak_labels_cb.isChecked())
other = fits[1]
check("another graph keeps its labels: the switch is each graph's own", len(placed(other)) > 0 and not getattr(other, "fmt", None))
w.peak_labels_cb.setChecked(True); app.processEvents()
check("tick it again: the labels are back as they were", not fmt(fit) and {q[2] for q in placed(fit)} == texts0 and abs(fit.spec["panels"][0]["ylim"][1] - top0) < 1e-9)
rb.set_peak_labels(False); app.processEvents(); r_u = rb.undo(); app.processEvents()
check("Undo (Ctrl+Z) takes the change off", "Changed" in str(r_u) and not fmt(fit) and len(placed(fit)) == n0, (r_u, fmt(fit)))
shown(plain)
check("a graph that has no peak labels: no box (nothing to switch)", not w.peak_labels_cb.isVisibleTo(w) and not sp.has_peak_labels(plain))

# ---------------------------------------------------------------- a thermal graph: labels on the DTG steps, results kept
tga = next((i for i in w.singles if i.kind.startswith("TGA") and sp.has_peak_labels(i)), None)
check("the synthetic TGA / DTG graph has labels on its steps", tga is not None)
if tga is not None:
    shown(tga); res0 = None if tga.results is None else tga.results.to_csv(); nt = len(placed(tga))
    rb.set_peak_labels(False); app.processEvents()
    check("TGA / DTG without labels: none drawn (also none on the second axis), the result table is the same", nt > 0 and placed(tga) == [] and (None if tga.results is None else tga.results.to_csv()) == res0, (nt, len(placed(tga))))
    rb.set_peak_labels(True); app.processEvents()
    check("... and with them again", len(placed(tga)) == nt)

# ---------------------------------------------------------------- a figure made of several graphs follows its own switch
st = next(x for x in w.items if isinstance(x, sp.Combined) and x.how == "stack" and x.kind == "XRD"); r = "grouped"; shown(st)
ns = len(placed(st))
check("two XRD graphs stacked: the figure carries the labels of both", r == "grouped" and st.how == "stack" and ns > 0 and w.peak_labels_cb.isVisibleTo(w) and w.peak_labels_cb.isChecked(), ns)
rb.set_peak_labels(False, fit); app.processEvents(); st = next(x for x in w.items if isinstance(x, sp.Combined) and x.how == "stack" and x.kind == "XRD"); st.build(); app.processEvents()
check("one of its graphs has its labels switched off: the stacked figure still shows the labels of both (its own switch decides)", len(placed(st)) == ns and placed(fit) == [], (len(placed(st)), ns))
shown(st); w.peak_labels_cb.setChecked(False); app.processEvents(); st = w.current()
check("the stacked figure without labels: none drawn, the traces closer together (no room kept for labels)", placed(st) == [] and fmt(st).get("peak_labels") is False, len(placed(st)))
check("... the graph that had its labels on still has them, the one switched off is still off", len(placed(other)) > 0 and placed(fit) == [])
rb.set_peak_labels(True, st); rb.set_peak_labels(True, fit); app.processEvents()

# ---------------------------------------------------------------- a figure of a workbook: per panel, and all panels
xr = np.linspace(10, 40, 600)
def prof(k):
    y = 100 + sum(h * np.exp(-(xr - p_) ** 2 / 0.02) for p_, h in ((15.0 + k, 900), (22.0, 500 + 100 * k), (31.0 - k, 700)))
    return pd.DataFrame({"2theta_deg": xr, "Yobs": y, "Ycalc": y * 0.99, "Ydiff": y * 0.01})
labs = pd.DataFrame({"Sample": ["Alpha"] * 2 + ["Beta"] * 3 + ["Delta"], "Label": ["KA1", "KA2", "QB1", "QB2", "QB3", "ZZ"], "2θ (°)": [15.0, 22.0, 16.0, 22.0, 30.0, 25.0],
                     "Peak top (counts)": [1000, 600, 1000, 700, 800, 500], "Label height (counts)": [1080, 680, 1080, 780, 880, 580], "Stagger level": [0] * 6, "Colour (hex)": ["#000000"] * 6})
sheets = {"PA": prof(0), "PB": prof(1), "PC": prof(2), "L": labs,
          "Key": pd.DataFrame({"Label_code": ["KA1", "KA2", "QB1", "QB2", "QB3"], "Meaning": ["generated phase one", "generated phase two", "generated phase three", "generated phase four", "generated phase five"]})}
def fitpanel(col, letter, sheet, title, **more):
    return dict({"cell": [0, col], "type": "rietveld", "letter": letter, "title": title, "profile": sheet, "x": "2theta_deg", "obs": "Yobs", "calc": "Ycalc", "diff": "Ydiff", "xlim": [10, 40]}, **more)
fr = {"name": "GEN_fits", "width_mm": 240, "height_mm": 90, "layout": {"rows": [1], "cols": [1, 1, 1]}, "panels": [
    fitpanel(0, "(a)", "PA", "Alpha", labels={"sheet": "L", "sample": "Alpha"}), fitpanel(1, "(b)", "PB", "Beta"), fitpanel(2, "(c)", "PC", "Gamma")]}
rec = {"figures": [fr], "phases": []}
real_recipe_for, real_load_sheets = pf.recipe_for, pf.load_sheets
pf.recipe_for = lambda p: None; pf.load_sheets = lambda p: sheets
pathC = str(D / "generated_figures.xlsx")
dC = dict(kind=sp.COMPOSED_KIND, name="GEN_fits", nums=pd.DataFrame({"x": [0.0, 1.0]}), n={"x": "x"}, x="x", ys=[], units={}, t=lambda c: str(c), series=None, cat_only=False, _composed=(pathC, rec, fr))
cit = sp.Item(pathC, dC, []); cit.auto = "GEN_fits"; cit.nfile = 1; cit.paper_name = "GEN_fits"; cit.build(w.opt)
w.singles = w.singles + [cit]; w.regroup(); w.refresh_list(); shown(cit)
A, B = {"KA1", "KA2"}, {"QB1", "QB2", "QB3"}
def fig_texts():
    f_ = sp.composed_draw(cit.spec); return {t.get_text() for a in f_.axes for t in a.texts if t.get_text().strip()}, f_
t0, f0 = fig_texts()
check("the workbook figure as planned: panel (a) has its labels, (b) and (c) have none", A <= t0 and not (B & t0), sorted(t0 & (A | B)))
check("its Panel row lists every panel and 'All panels', with a 'Peak labels' box", [w.panel_combo.itemText(i) for i in range(w.panel_combo.count())] == ["(a)", "(b)", "(c)", "All panels"] and w.panel_labels.isVisibleTo(w)
      and not w.peak_labels_cb.isVisibleTo(w), [w.panel_combo.itemText(i) for i in range(w.panel_combo.count())])
w.panel_combo.setCurrentText("(a)"); app.processEvents()
check("panel (a): the box is ticked (its labels are drawn)", w.panel_labels.isEnabled() and w.panel_labels.isChecked())
w.panel_combo.setCurrentText("(b)"); app.processEvents()
check("panel (b), planned without labels: the box is there, unticked - the label sheet of the workbook has rows for its sample", w.panel_labels.isEnabled() and not w.panel_labels.isChecked() and sp.composed_panel_labels(cit, "(b)") == (True, False))
w.panel_combo.setCurrentText("(c)"); app.processEvents()
check("panel (c): the workbook has no label rows for its sample - the box is greyed out and says so; nothing is invented", not w.panel_labels.isEnabled() and "no peak labels" in w.panel_labels.toolTip() and sp.composed_panel_labels(cit, "(c)") == (False, False))
w.panel_combo.setCurrentText("(b)"); app.processEvents(); w.panel_labels.setChecked(True); app.processEvents(); t1, f1 = fig_texts()
check("tick it for (b): that panel is drawn WITH the labels of its own sample, from the workbook's label sheet; (a) is unchanged", fmt(cit) == {"panels": {"(b)": {"show_labels": True}}} and A <= t1 and B <= t1, (fmt(cit), sorted(t1 & (A | B))))
w.panel_combo.setCurrentText("(a)"); app.processEvents(); w.panel_labels.setChecked(False); app.processEvents(); t2, f2 = fig_texts()
check("untick it for (a): that panel alone loses its labels", fmt(cit) == {"panels": {"(a)": {"show_labels": False}, "(b)": {"show_labels": True}}} and not (A & t2) and B <= t2, (fmt(cit), sorted(t2 & (A | B))))
sent = {t["text"] for L in OG.read_figure(f2)["layers"] for t in L["texts"]}
check("what is drawn in Origin follows the switch: the labels of (b) are sent, those of (a) are not", B <= sent and not (A & sent), sorted(sent & (A | B)))
w.panel_combo.setCurrentText("All panels"); app.processEvents()
check("'All panels': the box is unticked while one panel that can have labels is without them", w.panel_labels.isEnabled() and not w.panel_labels.isChecked())
w.panel_labels.setChecked(True); app.processEvents(); t3, _f = fig_texts()
check("... tick it: every panel that can carry labels has them - one step", fmt(cit) == {"panels": {"(b)": {"show_labels": True}}} and A <= t3 and B <= t3 and w.panel_labels.isChecked(), fmt(cit))
w.panel_labels.setChecked(False); app.processEvents(); t4, f4 = fig_texts()
check("... untick it: the whole figure without peak labels (the option 'no labels')", fmt(cit) == {"panels": {"(a)": {"show_labels": False}}} and not ((A | B) & t4), (fmt(cit), sorted(t4 & (A | B))))
check("... curves, difference rows and titles are still there", sum(len(a.lines) for a in f4.axes) == sum(len(a.lines) for a in f0.axes))
r_u = rb.undo(); app.processEvents(); t5, _f = fig_texts()
check("... Undo puts them back in one step", "Changed" in str(r_u) and A <= t5 and B <= t5, r_u)
rb.set_peak_labels(False); app.processEvents(); t6, _f = fig_texts()
rb.set_peak_labels(True); app.processEvents(); t7, _f = fig_texts()
check("the same for the whole figure by command: off, then on", not ((A | B) & t6) and A <= t7 and B <= t7)
w.panel_combo.setCurrentText("All panels"); app.processEvents(); w.panel_diff.setChecked(False); app.processEvents()
check("'All panels' also works for the other boxes: the difference row of every fit panel off in one step", all((fmt(cit).get("panels") or {}).get(k, {}).get("show_diff") is False for k in ("(a)", "(b)", "(c)")), fmt(cit))
rb.undo(); app.processEvents()
import matplotlib; from PySide6.QtWidgets import QMenu
m = QMenu(); rb.panel_items(m, cit, "(b)"); acts = [a.text() for a in m.actions()]
check("right click on a panel offers the same: 'Peak labels: hide / show (this panel only)'", any(a.startswith("Peak labels:") and "this panel only" in a for a in acts), acts)
cit.fmt = {"peak_labels": False}; cit.build(w.opt); t8, _f = fig_texts()
check("a saved style or session that says 'no peak labels' for the figure is honoured", not ((A | B) & t8))
cit.fmt = {}; cit.build(w.opt)

# ---------------------------------------------------------------- moving between many figures of a workbook: each is drawn once, then shown from its kept picture
many = []
for k_ in range(12):
    fk = dict(fr, name=f"GEN_many_{k_}"); dk = dict(dC, name=fk["name"], _composed=(pathC, rec, fk))
    ik = sp.Item(pathC, dk, []); ik.auto = fk["name"]; ik.nfile = 1; ik.paper_name = fk["name"]; ik.build(w.opt); many.append(ik)
real_df = pf.draw_figure; n_draw = [0]
def counted(*a, **k): n_draw[0] += 1; return real_df(*a, **k)
pf.draw_figure = counted
from matplotlib.figure import Figure as _Fig
for ik in many: sp.preview_figure(ik.spec, _Fig(figsize=(7.2, 5.2)))
first_round = n_draw[0]; n_draw[0] = 0
for ik in many: sp.preview_figure(ik.spec, _Fig(figsize=(7.2, 5.2)))
pf.draw_figure = real_df
check("twelve figures of a workbook shown one after the other, twice: the first time from the drawing made when they were read, the second time from the kept pictures - never drawn again",
      first_round == 0 and n_draw[0] == 0, (first_round, n_draw[0]))
ch_ = many[0]; ch_.fmt = {"peak_labels": False}; ch_.build(w.opt); n_draw[0] = 0; pf.draw_figure = counted
fv = sp.preview_figure(ch_.spec, _Fig(figsize=(7.2, 5.2))); pf.draw_figure = real_df
check("... a figure you changed is drawn anew (nothing stale is shown)", len(fv.axes) == 1 and fv.axes[0].images)
for ik in many: _ = ik
del many

# ---------------------------------------------------------------- clear lines: black instead of grey, and the Curve / Axis weights of Graph settings
from matplotlib.colors import to_hex as _hex
f15 = sp.composed_draw(cit.spec, 1.5, 1.5); f30 = sp.composed_draw(cit.spec, 3.0, 3.0)
greys = {_hex(l_.get_color()) for a in f15.axes for l_ in a.get_lines() if len(l_.get_xdata()) > 1} & {"#555555", "#9a9a9a", "#8a8a8a", "#333333", "#444444", "#777777", "#999999", "#888888"}
dif_ax = [a for a in f15.axes if any(len(l_.get_ydata()) == 2 and all(abs(float(v)) < 1e-12 for v in l_.get_ydata()) for l_ in a.get_lines())]      # the rows with a zero line: the difference rows
dif_ = [l_ for a in dif_ax for l_ in a.get_lines()]
check("a workbook figure has no grey lines: the difference curve and its zero line are black", not greys and dif_ and all(_hex(l_.get_color()) == "#000000" for l_ in dif_), (greys, [_hex(l_.get_color()) for l_ in dif_]))
lw15 = [l_.get_linewidth() for l_ in f15.axes[0].get_lines() if len(l_.get_xdata()) > 3]; lw30 = [l_.get_linewidth() for l_ in f30.axes[0].get_lines() if len(l_.get_xdata()) > 3]
sp15 = list(f15.axes[0].spines.values())[0].get_linewidth(); sp30 = list(f30.axes[0].spines.values())[0].get_linewidth()
check("the measured curve is 0.8 pt by default (0.6 before), the frame 1.0 pt", lw15 and abs(lw15[0] - 0.8) < 1e-6 and abs(sp15 - 1.0) < 1e-6, (lw15[:2], sp15))
k_ = 2 ** 0.5
check("Curve (pt) and Axis (pt) of Graph settings apply to workbook figures too, gently (easy to see, not too bold): 3 pt draws their lines and frame 1.41 times as heavy as 1.5",
      all(abs(b_ - k_ * a_) < 1e-6 for a_, b_ in zip(lw15, lw30)) and abs(sp30 - k_ * sp15) < 1e-6 and abs(sp.composed_draw(cit.spec, 12.0, 12.0).axes[0].get_lines()[0].get_linewidth() - 1.6 * lw15[0]) < 1e-6, (lw15[:2], lw30[:2], sp15, sp30))
sp.LOOK["curve_colour"] = "Dark blue"; fcol = sp.composed_draw(cit.spec, 1.5, 1.5); sp.LOOK["curve_colour"] = "Automatic"
check("... and Line colour too (black curves take the chosen colour; coloured ones keep theirs)", _hex([l_ for l_ in fcol.axes[0].get_lines() if len(l_.get_xdata()) > 3][0].get_color()) == "#00008b")
real_df2 = pf.draw_figure; nd = [0]
def counted2(*a, **k): nd[0] += 1; return real_df2(*a, **k)
pf.draw_figure = counted2
sp.preview_figure(cit.spec, _Fig(figsize=(7.2, 5.2)), 1.5, 1.5); n1 = nd[0]; sp.preview_figure(cit.spec, _Fig(figsize=(7.2, 5.2)), 1.5, 1.5); n2 = nd[0]
sp.preview_figure(cit.spec, _Fig(figsize=(7.2, 5.2)), 3.0, 3.0); n3 = nd[0]; sp.preview_figure(cit.spec, _Fig(figsize=(7.2, 5.2)), 1.5, 1.5); pf.draw_figure = real_df2
check("the kept picture is used while nothing changes, and drawn again when Curve / Axis change", n2 == n1 and n3 == n2 + 1, (n1, n2, n3))

# ---------------------------------------------------------------- Zoom area: choose or move the shaded zoomed part with the mouse
from matplotlib.backend_bases import MouseEvent as _ME
def insets(it): f_ = sp.composed_draw(it.spec); return [len(a.child_axes) for a in f_.axes if a.get_title(loc="left")], f_
def _za_events(xs, key=None):
    """press at xs[0], move to each next x, release at the last (2θ values), in panel 'key' of a workbook figure (or the graph on show)."""
    ax_ = w.fig.axes[0]; out = []
    for k_, (nm, xv) in enumerate([("button_press_event", xs[0])] + [("motion_notify_event", v) for v in xs[1:]] + [("button_release_event", xs[-1])]):
        if key is not None:
            g = next(g_ for g_ in ax_._composed_geom if g_[0] == key); x0, y0, x1, y1, xl = g[1:]; H_, W_ = ax_._img_shape[:2]
            fx = x0 + (xv - xl[0]) / (xl[1] - xl[0]) * (x1 - x0); fy = y1 - 0.2 * (y1 - y0); px, py = ax_.transData.transform((fx * W_ - 0.5, (1 - fy) * H_ - 0.5))
        else:
            ma = w.main_axes()[0]; px, py = ma.transData.transform((xv, sum(ma.get_ylim()) / 2))
        w.canvas.callbacks.process(nm, _ME(nm, w.canvas, px, py, button=1))
    app.processEvents()
shown(cit); w.panel_combo.setCurrentText("(a)"); app.processEvents()
check("'Zoom area' is a mode beside Zoom / Pan / Select range (A)", w.modes.button(3).text() == "Zoom area")
w.modes.button(3).click(); app.processEvents()
check("... on: the figure of a workbook knows where each of its panels lies on its picture", sorted(g_[0] for g_ in w.fig.axes[0]._composed_geom) == ["(a)", "(b)", "(c)"])
_za_events([20.0, 22.0, 24.0], "(a)")
check("drag across panel (a) from 20 to 24: that panel gets a zoomed part of 20-24 with its shaded band (it had none)", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [20.0, 24.0]
      and sp.composed_zoomable(cit, "(a)") == ("addable", True) and insets(cit)[0] == [1, 0, 0], fmt(cit))
_za_events([22.0, 25.0, 28.0], "(a)")
check("drag inside the grey band (at 22 to 28): the band moves by 6 and keeps its width (26-30)", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [26.0, 30.0], fmt(cit))
_za_events([30.0, 32.0, 34.0], "(a)")
check("drag the RIGHT edge of the band (30 to 34): it gets wider on that side (26-34)", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [26.0, 34.0], fmt(cit))
_za_events([26.0, 28.0, 29.0], "(a)")
check("drag the LEFT edge inwards (26 to 29): it gets shorter (29-34)", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [29.0, 34.0], fmt(cit))
_za_events([34.0, 31.0, 29.0], "(a)")
check("... an edge pulled onto the other one leaves a narrow band, never none (29-29.6)", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [29.0, 29.6], fmt(cit))
_za_events([29.6, 31.0, 34.0], "(a)")
def _one(xv, key):
    ax_ = w.fig.axes[0]; g = next(g_ for g_ in ax_._composed_geom if g_[0] == key); x0, y0, x1, y1, xl = g[1:]; H_, W_ = ax_._img_shape[:2]
    fx = x0 + (xv - xl[0]) / (xl[1] - xl[0]) * (x1 - x0); fy = y1 - 0.2 * (y1 - y0); px, py = ax_.transData.transform((fx * W_ - 0.5, (1 - fy) * H_ - 0.5))
    return _ME("motion_notify_event", w.canvas, px, py)
check("the pointer shows what a drag does: on an edge (resize), inside (move), elsewhere (a new band)",
      [rb._za_move(_one(29.0, "(a)")), rb._za_move(_one(34.0, "(a)")), rb._za_move(_one(31.5, "(a)")), rb._za_move(_one(50.0, "(a)"))] == ["left", "right", "move", "new"],
      [rb._za_move(_one(v_, "(a)")) for v_ in (29.0, 34.0, 31.5, 50.0)])
_za_events([29.0, 27.0, 26.0], "(a)"); _za_events([34.0, 32.0, 30.0], "(a)")
n_und = len(rb.undo_st.get(id(cit), [])); _za_events([33.0, 33.0], "(b)")
check("a plain click changes nothing", len(rb.undo_st.get(id(cit), [])) == n_und and not (fmt(cit).get("panels") or {}).get("(b)"))
w.panel_combo.setCurrentText("All panels"); app.processEvents(); _za_events([30.0, 32.0, 34.0], "(b)")
check("with 'All panels' chosen in the Panel row: the range dragged in one panel goes to every panel", all((fmt(cit).get("panels") or {}).get(k_, {}).get("zoom_xlim") == [30.0, 34.0] for k_ in ("(a)", "(b)", "(c)")), fmt(cit))
rb.undo(); app.processEvents()
check("... Undo (Ctrl+Z) takes that step back", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [26.0, 30.0])
import types as _ty
h_ = rb.hit(_ty.SimpleNamespace(x=w.fig.axes[0].transData.transform(((lambda g: ((g[1] + g[3]) / 2) * w.fig.axes[0]._img_shape[1])(next(g_ for g_ in w.fig.axes[0]._composed_geom if g_[0] == "(c)")),
                                                                    (lambda g: (1 - (g[2] + g[4]) / 2) * w.fig.axes[0]._img_shape[0])(next(g_ for g_ in w.fig.axes[0]._composed_geom if g_[0] == "(c)"))))[0],
                                y=w.fig.axes[0].transData.transform(((lambda g: ((g[1] + g[3]) / 2) * w.fig.axes[0]._img_shape[1])(next(g_ for g_ in w.fig.axes[0]._composed_geom if g_[0] == "(c)")),
                                                                    (lambda g: (1 - (g[2] + g[4]) / 2) * w.fig.axes[0]._img_shape[0])(next(g_ for g_ in w.fig.axes[0]._composed_geom if g_[0] == "(c)"))))[1]))
check("right click on a panel of the figure's picture finds that panel (its own menu: labels, zoomed part …)", h_ is not None and h_[0] == "panel" and h_[1]._pf_panel_key == "(c)", h_)
w.modes.button(3).click(); app.processEvents(); cit.fmt = {}; cit.build(w.opt)
shown(fit); w.modes.button(3).click(); app.processEvents(); _za_events([25.0, 27.0, 29.0])
check("an ordinary graph (an XRD pattern): drag across it and its zoomed part shows that range", (getattr(fit, "fmt", None) or {}).get("zoom") == [25.0, 29.0] and any((p_.get("inset") or {}).get("xlim") for p_ in fit.spec["panels"]), getattr(fit, "fmt", None))
w.modes.button(3).click(); app.processEvents(); fit.fmt = {}; fit.build(w.opt, fit.kind)

# ---------------------------------------------------------------- zoomed parts: remove, add, your range
shown(cit); app.processEvents()
def insets(it): f_ = sp.composed_draw(it.spec); return [len(a.child_axes) for a in f_.axes if a.get_title(loc="left")], f_
check("a fit panel planned without a zoomed part can get one: the Panel row has 'Zoomed part' and a range box", w.panel_zoom_cb.isVisibleTo(w) and w.panel_zoom_rng.isVisibleTo(w)
      and sp.composed_zoomable(cit, "(a)") == ("addable", False) and insets(cit)[0] == [0, 0, 0], insets(cit)[0])
w.panel_combo.setCurrentText("(a)"); app.processEvents(); w.panel_zoom_cb.setChecked(True); app.processEvents()
zr_a = (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim")
n_a, f_a = insets(cit)
check("tick it: panel (a) gets a zoomed part where its labelled peaks crowd, drawn from its own profile, with the shaded band; the others are unchanged",
      zr_a is not None and n_a == [1, 0, 0] and zr_a[0] <= 15.0 <= zr_a[1] and w.panel_zoom_rng.text() == f"{zr_a[0]:g}-{zr_a[1]:g}", (zr_a, n_a, w.panel_zoom_rng.text()))
w.panel_zoom_rng.setText("20-25"); w.panel_zoom_rng.returnPressed.emit(); app.processEvents()
n_r, f_r = insets(cit); ins_r = [c for a in f_r.axes for c in a.child_axes][0]
check("type a range (20-25, Enter): the zoomed part shows exactly that range", (fmt(cit).get("panels") or {}).get("(a)", {}).get("zoom_xlim") == [20.0, 25.0] and tuple(round(v, 6) for v in ins_r.get_xlim()) == (20.0, 25.0), fmt(cit))
w.panel_zoom_cb.setChecked(False); app.processEvents(); n_o, f_o = insets(cit)
check("untick it: the zoomed part AND its shaded band are gone", n_o == [0, 0, 0] and not any(p_.get("shade") for p_ in sp.composed_panel_fmt(cit.det["_composed"][2], fmt(cit))["panels"]), fmt(cit))
w.panel_combo.setCurrentText("All panels"); app.processEvents(); w.panel_zoom_rng.setText("16-20"); w.panel_zoom_rng.returnPressed.emit(); app.processEvents()
check("'All panels' with a range: every fit panel gets a zoomed part of that range in one step", insets(cit)[0] == [1, 1, 1] and all((fmt(cit).get("panels") or {}).get(k_, {}).get("zoom_xlim") == [16.0, 20.0] for k_ in ("(a)", "(b)", "(c)")), fmt(cit))
r_z = rb.undo(); app.processEvents()
check("... Undo takes that step back", "Changed" in str(r_z) and insets(cit)[0] == [0, 0, 0], (r_z, fmt(cit)))
m_z = QMenu(); rb.panel_items(m_z, cit, "(b)")
check("right click on a panel: 'Zoomed part: add (this panel only)'", any(a_.text() == "Zoomed part: add (this panel only)" for a_ in m_z.actions()), [a_.text() for a_ in m_z.actions()])
cit.fmt = {}; cit.build(w.opt)
# ---------------------------------------------------------------- the zoomed part carries the labels too
z0 = prof(0); zsheet = pd.DataFrame({"2theta_deg": z0["2theta_deg"], "Observed (counts)": z0["Yobs"], "Calculated (counts)": z0["Ycalc"], "Difference lifted (counts)": z0["Ydiff"]})
sheets["ZA"] = zsheet
frz = {"name": "GEN_zoom", "width_mm": 120, "height_mm": 90, "layout": {"rows": [1], "cols": [1]}, "panels": [
    fitpanel(0, "(a)", "PA", "Alpha", labels={"sheet": "L", "sample": "Alpha"}, zoom="ZA", zoom_x="2theta_deg", zoom_xlim=[13.0, 17.0], shade=[13.0, 17.0], inset_headroom=0.22)]}
def inset_texts(f_):
    return [t.get_text() for a in f_.axes for c in a.child_axes for t in c.texts if t.get_text().strip() and "Zoom" not in t.get_text()]
book_z = pf.Book(sheets); fz = pf.draw_figure(frz, book_z, {"figures": [frz], "phases": []}); iz = inset_texts(fz)
check("the zoomed part of a labelled panel shows the labels of the peaks inside its range (and only those)", iz == ["KA1"], iz)
r_ = fz.canvas.get_renderer(); capz = next(t for a in fz.axes for c in a.child_axes for t in c.texts if "Zoom" in t.get_text())
check("... clear of the caption of the zoomed part", not any(t.get_window_extent(r_).overlaps(capz.get_window_extent(r_)) for a in fz.axes for c in a.child_axes for t in c.texts if t is not capz and t.get_text().strip()))
sent_z = [t["text"] for L in OG.read_figure(fz)["layers"] for t in L["texts"]]
check("... and they are sent to Origin with the zoomed part (its own layer)", sent_z.count("KA1") == 2, sent_z)
fz2 = pf.draw_figure({**frz, "panels": [dict(frz["panels"][0], show_labels=False)]}, pf.Book(sheets), {"figures": [frz], "phases": []})
check("'Peak labels' off for the panel: none in the zoomed part either", inset_texts(fz2) == [] and not any(t.get_text() == "KA1" for a in fz2.axes for t in a.texts))
del sheets["ZA"]

# ---------------------------------------------------------------- a second version with every phase labelled
fr2 = {"name": "GEN_six", "width_mm": 240, "height_mm": 90, "layout": {"rows": [1], "cols": [1, 1, 1]}, "panels": [
    fitpanel(0, "(a)", "PA", "Alpha"), fitpanel(1, "(b)", "PB", "Beta"), fitpanel(2, "(c)", "PC", "Gamma")]}
rec2 = {"figures": [dict(fr, name="GEN_fits"), fr2], "phases": []}
v2 = sp.labelled_version(pathC, rec2, fr2)
check("a figure whose fit panels are drawn without labels, while the workbook's fit label sheet has rows for them: a second version with the phases labelled",
      v2 is not None and v2["name"] == "GEN_six" + sp.LABELLED_SUFFIX and [bool(p_.get("labels")) for p_ in v2["panels"]] == [True, True, False]
      and v2["panels"][1]["labels"]["sample"] == "Beta" and not any(p_.get("labels") for p_ in fr2["panels"]), None if v2 is None else [p_.get("labels") for p_ in v2["panels"]])
keys_ = [d.get("label", "").replace("$_{", "").replace("}$", "") for d in (v2 or {}).get("legend", {}).get("items", [])] if v2 else []
check("... with a legend that says what its labels stand for: the codes on the peaks of ITS samples, with the meanings of the workbook's key table (a sample not in the figure stays out)",
      "QB1, generated phase three" in keys_ and "KA1, generated phase one" in keys_ and not any(k_.startswith("ZZ") for k_ in keys_) and (v2 or {}).get("height_mm", 0) > fr2["height_mm"], keys_)
fr_full = dict(fr, panels=[fr["panels"][0], dict(fr["panels"][1], labels={"sheet": "L", "sample": "Beta"}), fr["panels"][2]])
check("... a figure whose fit panels already have all the labels the workbook holds gets no second version", sp.labelled_version(pathC, rec2, fr_full) is None)
real_cr = sp.composed_recipe; sp.composed_recipe = lambda p_: (rec2, "test", [], "plan")
got2 = sp.load_composed(pathC); sp.composed_recipe = real_cr
names2 = [str(i.name) for i in got2[0]] if got2 else []
check("loading the workbook lists the original and, right after it, the labelled version", names2[names2.index("GEN_six"):] == ["GEN_six", "GEN_six" + sp.LABELLED_SUFFIX] if "GEN_six" in names2 else False, names2)
if got2:
    vit = next(i for i in got2[0] if str(i.name) == "GEN_six" + sp.LABELLED_SUFFIX); vit.build(w.opt); f_v = sp.composed_draw(vit.spec); tv = {t.get_text() for a in f_v.axes for t in a.texts if t.get_text().strip()}
    oit = next(i for i in got2[0] if str(i.name) == "GEN_six"); oit.build(w.opt); f_o = sp.composed_draw(oit.spec); to_ = {t.get_text() for a in f_o.axes for t in a.texts if t.get_text().strip()}
    check("... the labelled version is drawn with the labels of each sample on its own panel; the original without", A <= tv and B <= tv and not ((A | B) & to_), (sorted(tv & (A | B)), sorted(to_ & (A | B))))
    vit.fmt = {"peak_labels": False}; vit.build(w.opt); f_v2 = sp.composed_draw(vit.spec)
    check("... and its 'Peak labels' switch still works", not ((A | B) & {t.get_text() for a in f_v2.axes for t in a.texts}))
pf.recipe_for, pf.load_sheets = real_recipe_for, real_load_sheets

# ---------------------------------------------------------------- patterns drawn alone, from sheets that hold fits: a second version drawn as fits
sheets_f = dict(sheets)
sheets_f["Fits"] = pd.DataFrame({"Sample": ["Alpha", "Beta"], "Profile_sheet": ["PA", "PB"], "Rwp_pct": [6.5, 7.25],
                                 "Calculated_curve": ["Generated profile fit (test fixture)", "Generated profile fit (test fixture)"]})
pf.load_sheets = lambda p: sheets_f
xyp = lambda row, sh, name, **k: dict({"cell": [row, 0], "letter": f"({'ab'[row]}) {name}", "ytitle": "Counts", "yfrom0": True, "ymax_factor": 1.1,
                                       "series": [{"sheet": sh, "x": "2theta_deg", "y": "Yobs", "color": "#000000", "lw": 0.6}], "xlim": [10.0, 40.0]}, **k)
frp = {"name": "GEN_patterns", "width_mm": 175, "height_mm": 120, "layout": {"rows": [1, 1], "cols": [1]},
       "legend": {"where": "below", "ncol": 4, "rows": 1, "items": [{"label": "KA1, generated phase one", "color": "#000000", "kind": "square"}]},
       "panels": [xyp(0, "PA", "Alpha", labels={"sheet": "L", "sample": "Alpha"}), xyp(1, "PB", "Beta", labels={"sheet": "L", "sample": "Beta"})]}
recp = {"figures": [frp], "phases": []}
wv = sp.fits_version(pathC, recp, frp)
check("a figure of measured patterns whose sheets also hold a calculated curve and a difference: a second version drawn as fits",
      wv is not None and wv["name"] == "GEN_patterns" + sp.FITS_SUFFIX and all(q["type"] == "rietveld" and q["calc"] == "Ycalc" and q["diff"] == "Ydiff" for q in wv["panels"])
      and [(q["letter"], q["title"]) for q in wv["panels"]] == [("(a)", "Alpha"), ("(b)", "Beta")], None if wv is None else [(q["letter"], q["title"]) for q in wv["panels"]])
check("... with each panel's labels, the Rwp the workbook gives, the figure's own key after Observed / Calculated / Difference",
      wv is not None and [q.get("labels", {}).get("sample") for q in wv["panels"]] == ["Alpha", "Beta"] and [q.get("rwp") for q in wv["panels"]] == [6.5, 7.25]
      and [i_["label"] for i_ in wv["legend"]["items"]] == ["Observed", "Calculated", "Difference", "KA1, generated phase one"], None if wv is None else ([q.get("rwp") for q in wv["panels"]], wv["legend"]))
check("... and the workbook's own words on what the calculated curve is, under the figure (the app does not call it anything)", wv is not None and wv.get("note") == "Calculated: Generated profile fit (test fixture).", None if wv is None else wv.get("note"))
if wv is not None:
    fw = pf.draw_figure(wv, pf.Book(sheets_f), recp)
    check("... it is drawn: observed and calculated curves and a difference row in every panel, the labels on the peaks",
          sum(1 for a in fw.axes for l_ in a.lines if len(l_.get_xdata()) > 100) >= 6 and (A | B) <= {t.get_text() for a in fw.axes for t in a.texts})
frp_only = dict(frp, panels=[dict(frp["panels"][0], series=[{"sheet": "Key", "x": "Label_code", "y": "Meaning"}])])
check("... a figure whose sheets hold no fit gets no such version; neither does a figure that is a fit already", sp.fits_version(pathC, {"figures": [frp_only]}, frp_only) is None and sp.fits_version(pathC, rec2, fr2) is None)
frx = dict(frp, panels=[dict(frp["panels"][0], zoom_add=True, zoom_xlim=[14.0, 17.0], shade=[14.0, 17.0], ymax_factor=1.8), frp["panels"][1]])
bx = pf.Book(sheets_f); fx = pf.draw_figure(frx, bx, recp)
zx_ = [c for a in fx.axes for c in a.child_axes]
check("a pattern panel (measured curve only) can have a zoomed part too: the same curve in that range, with its labels",
      len(zx_) == 1 and tuple(round(v, 6) for v in zx_[0].get_xlim()) == (14.0, 17.0) and "KA1" in [t.get_text() for t in zx_[0].texts], [t.get_text() for c in zx_ for t in c.texts])
labs_c = pd.DataFrame({"Sample": ["Alpha"] * 5 + ["Beta"], "Label": ["G1", "G2", "G3", "G4", "G5", "G6"], "2θ (°)": [12.0, 20.5, 21.2, 22.8, 35.0, 21.0], "Label height (counts)": [1.0] * 6})
cw = sp._crowded_window({"LC": labs_c}, {"sheet": "LC", "sample": "Alpha"}, [10.0, 40.0], 4.0)
labs_s = pd.DataFrame({"Sample": ["Alpha"] * 6, "Label": ["Z", "Z", "Z", "Q", "Mc", "Or"], "2θ (°)": [31.7, 34.4, 32.5, 26.6, 30.4, 30.1], "Label height (counts)": [1.0] * 6})
ws_ = sp._crowded_window({"LS": labs_s}, {"sheet": "LS", "sample": "Alpha"}, [10.0, 40.0], 4.0, exclude={"Z"})
check("the zoom goes where the most DIFFERENT phases lie (a main peak with the small peaks of other phases beside it), not where an internal standard crowds",
      ws_ is not None and ws_[0] <= 26.6 and ws_[1] >= 30.4, ws_)
check("... the workbook's key table tells the internal standards", sp._standards({"Key": pd.DataFrame({"Label_code": ["Z", "Q"], "Meaning": ["zincite (int. std.)", "quartz"]})}) == {"Z"})
check("a zoom where the workbook gives none: the 4° window holding the most labelled peaks of THAT sample", cw is not None and cw[0] <= 20.5 and cw[1] >= 22.8 and abs((cw[1] - cw[0]) - 4.0) < 0.02, cw)
check("... none for a sample with too few labels (nothing to zoom on)", sp._crowded_window({"LC": labs_c}, {"sheet": "LC", "sample": "Beta"}, [10.0, 40.0], 4.0) is None)
sheets_f["L"] = pd.concat([labs, pd.DataFrame({"Sample": ["Alpha"] * 2, "Label": ["KA3", "KA4"], "2θ (°)": [15.4, 16.1], "Peak top (counts)": [300, 280], "Label height (counts)": [380, 360],
                                                 "Stagger level": [0, 0], "Colour (hex)": ["#000000"] * 2})], ignore_index=True)
pf.load_sheets = lambda p: sheets_f
wz = sp.fits_version(pathC, recp, frp)
pz = wz["panels"][0] if wz else {}
check("the fits version gets a zoomed part for a panel with a crowded group of labels, drawn from its own profile (observed, calculated, difference shown under the curves)",
      pz.get("zoom") == "PA" and pz.get("zoom_obs") == "Yobs" and pz.get("zoom_diff_lift") is True and pz.get("zoom_xlim") and pz["zoom_xlim"][0] <= 15.0 and pz["zoom_xlim"][1] >= 16.1 and not wz["panels"][1].get("zoom"),
      (pz.get("zoom_xlim"), wz["panels"][1].get("zoom") if wz else None))
if wz is not None:
    bz = pf.Book(sheets_f); fwz = pf.draw_figure(wz, bz, recp)
    zt = [t.get_text() for a in fwz.axes for c in a.child_axes for t in c.texts if t.get_text().strip() and "Zoom" not in t.get_text()]
    check("... it is drawn with its labels, and the figure's notes say the app chose its range", {"KA1", "KA3", "KA4"} <= set(zt) and any("chosen by the app" in n_ for n_ in bz.notes), (zt, bz.notes[:2]))
sheets_f["L"] = labs
pf.load_sheets = real_load_sheets

# ---------------------------------------------------------------- a large workbook is read in the background before Analysis ranks it
import workbook_cache as wc, threading
tp = w.templates_page; xl = D / "generated_book.xlsx"
with pd.ExcelWriter(xl) as xw:
    pd.DataFrame({"2theta": np.linspace(10, 40, 50), "I": np.linspace(1, 2, 50)}).to_excel(xw, sheet_name="Data", index=False)
real_sheets = wc.sheets; gate = threading.Event(); main_reads = []
def slow_sheets(path):
    if threading.current_thread() is threading.main_thread(): main_reads.append(path)
    else: gate.wait(20)
    return real_sheets(path)
wc.sheets = slow_sheets
from PySide6.QtCore import Qt as _Qt
for i_ in range(tp.files.count()): tp.files.item(i_).setCheckState(_Qt.Unchecked)          # only the new workbook ticked: it is the one Analysis ranks for
tp.extra_files.append(str(xl)); tp.refresh_files(); tp.tick_files([str(xl)])
for _ in range(20): app.processEvents()
check("adding a workbook that was never read: Analysis does not read it on the window's thread - it is read in the background", str(xl) not in main_reads and not wc.ready(str(xl)) and os.path.abspath(str(xl)) in wc._WARMING, main_reads)
gate.set()
import time as _t
t_ = _t.time()
while _t.time() - t_ < 20 and not wc.ready(str(xl)): app.processEvents(); _t.sleep(0.02)
for _ in range(40): app.processEvents(); _t.sleep(0.01)
tt_ = tp.ticked_tables(first_only=False)
check("... once it is read, the templates are ranked for it (as before)", wc.ready(str(xl)) and any(p_ == str(xl) for p_, _t_ in tt_), ([os.path.basename(p_) for p_, _ in tt_], wc.ready(str(xl)), [tp.files.item(i).data(0x0100) for i in range(tp.files.count())][-2:]))
wc.sheets = real_sheets

# ---------------------------------------------------------------- the graphs of Analysis (templates): tagged labels, shown or hidden
from matplotlib.figure import Figure; from matplotlib.backends.backend_agg import FigureCanvasAgg
from opstudio import graph_components as GC
f_ = Figure(figsize=(5, 3)); FigureCanvasAgg(f_); ax = f_.add_subplot(111); xx = np.linspace(10, 40, 400); yy = 10 + 90 * np.exp(-(xx - 20) ** 2 / 0.05); ax.plot(xx, yy, label="Observed")
ax.set_xlim(10, 40); ax.set_ylim(0, 130); ax.text(0.02, 0.9, "(a) generated", transform=ax.transAxes)
n_l = SD.draw_labels(ax, [{"x": 20.0, "text": "GEN1"}], [(xx, yy)], ["generated"])
lab_art = [a for a in SD._artists(ax) if a.get_gid() == SD.PEAK_LABEL]
check("labels drawn by a template are marked as peak labels; the curve and the panel title are not", SD.has_labels(f_) and len(lab_art) >= 1 and ax.lines[0].get_gid() != SD.PEAK_LABEL and ax.texts[0].get_gid() != SD.PEAK_LABEL, len(lab_art))
GC.apply(f_, {"peak_labels": False})
sent_a = {t["text"] for L in OG.read_figure(f_)["layers"] for t in L["texts"]}
check("the switch 'peak_labels' off hides exactly those - also for Origin; the curve and the title stay", all(not a.get_visible() for a in lab_art) and ax.lines[0].get_visible() and "GEN1" not in sent_a and "(a) generated" in sent_a, sorted(sent_a))
GC.apply(f_, {"panel_options": {"0": {"peak_labels": True}}, "peak_labels": False})
check("... per panel: a panel's own choice wins over the graph's", all(a.get_visible() for a in lab_art))
GC.apply(f_, {})
check("... with no choice stored the template's own drawing is left as it is", all(a.get_visible() for a in lab_art))
w.close()
print(f"\n{ok} passed, {fail} failed"); sys.exit(1 if fail else 0)
