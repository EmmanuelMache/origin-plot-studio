"""A figure a workbook describes itself, with two y axes per panel: a sheet of plot settings (one column per panel: data
sheet, x column, left and right y column, titles, ranges, tick steps, a dashed line) and a sheet of texts (panel, text,
where it stands and where its arrow points, in the units of the axis the row names). The app lists that figure first,
draws it as the sheets say (left curve black, right curve and its axis red, legend in the panel, the texts with their
arrows, a dashed line), lets the texts be switched off like peak labels, and sends the same to Origin (texts, arrows,
a linked right axis). All data here is a GENERATED TEST FIXTURE - not measured data."""
import re, os, sys, tempfile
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
import numpy as np, openpyxl
import smart_plots as sp, paper_figures as pf, auto_recipe as ar
from opstudio import origin as OG

# ------------------------------------------------------------------ the generated workbook
D = Path(tempfile.mkdtemp()); WB = D / "generated_twin_axes_fixture.xlsx"
def curves(drop, at, width, bump=0.08):
    t = np.arange(40, 1001, 1.0)
    tg = 100 + bump * np.exp(-((t - 50) / 15) ** 2) - drop / (1 + np.exp(-(t - at) / width))
    dtg = np.gradient(tg, t); return t, tg, dtg
wb = openpyxl.Workbook(); wb.remove(wb.active)
r = wb.create_sheet("Read me"); r.append(["GENERATED TEST FIXTURE - not measured data"])
specs = [("generated_one", 30.0, 850, 25), ("generated_two", 0.6, 600, 40)]
for name, drop, at, width in specs:
    s = wb.create_sheet(name); s.append(["Temperature", "TG", "DTG"]); s.append(["°C", "%", "%/°C"]); s.append([name, name + " TG", name + " DTG"])
    t, tg, dtg = curves(drop, at, width)
    for k, (a, b, c) in enumerate(zip(t, tg, dtg)): s.append([float(a), round(float(b), 5), None if k < 20 else round(float(c), 7)])
L = wb.create_sheet("Labels")
L.append(["Panel", "Label text", "Text X (°C)", "Text Y", "Text Y axis", "Arrow tip X (°C)", "Arrow tip Y", "Arrow tip axis", "Colour", "Style", None,
          "Text X is the left edge of the text; headline lines are centred on Text X."])
L.append(["(a) generated one", "Headline of panel a", 520, 104, "TG", None, None, None, "red", "bold"])
L.append(["(a) generated one", "Step of panel a\n(two lines)", 150, 85, "TG", 850, -0.3, "DTG", "red", "normal"])
L.append(["(a) generated one", "Dashed line note", 585, 90, "TG", None, None, None, "grey", "normal"])
L.append(["(b) generated two", "Headline of panel b", 520, 100.25, "TG", None, None, None, "red", "bold"])
L.append(["(b) generated two", "Step of panel b", 150, 99.6, "TG", 600, 99.7, "TG", "blue", "normal"])
L.append(["(z) not a panel", "A text of no panel", 100, 50, "TG", None, None, None, "red", "normal"])
P = wb.create_sheet("Plot settings")
rows = [("Setting", "(a) generated one", "(b) generated two", "Note"),
        ("Data sheet", "generated_one", "generated_two", "Sheet holding the curves"),
        ("X column", "Temperature", "Temperature", None),
        ("Left Y column (black line)", "TG", "TG", "Legend text: Mass curve"),
        ("Right Y column (red line)", "DTG", "DTG", "Legend text: Rate curve; natural sign"),
        ("X axis title", "Temperature (°C)", "Temperature (°C)", "Show only under the last panel"),
        ("Left Y axis title", "Mass (%)", "Mass (%)", None), ("Right Y axis title", "DTG (%/°C)", "DTG (%/°C)", "Red axis, ticks and title"),
        ("X min", 40, 40, None), ("X max", 1000, 1000, None), ("X major tick step", 200, 200, None),
        ("Left Y min", 60, 99.2, None), ("Left Y max", 108, 100.35, None), ("Left Y major tick step", 10, 0.2, None),
        ("Right Y min", -0.42, -0.004, None), ("Right Y max", 0.06, 0.0006, None), ("Right Y major tick step", 0.1, 0.001, None),
        ("Vertical dashed line at X (°C)", 573, 573, "Grey dashed"), ("Line width (pt)", 2.0, 2.0, None)]
for row in rows: P.append(list(row))
wb.save(WB)

# ------------------------------------------------------------------ recognised
sheets = ar.load(str(WB)); kinds = {k: ar.classify(k, v) for k, v in sheets.items()}
check("the sheet of plot settings is recognised as settings", kinds.get("Plot settings") == "settings", kinds)
check("the sheet of texts is recognised as texts", kinds.get("Labels") == "texts", kinds)
check("the data sheets stay data sheets", kinds.get("generated_one") == "xy" and kinds.get("generated_two") == "xy", kinds)
tab = ar.settings_table(sheets["Plot settings"])
check("one panel per column of the settings, the Note column is not a panel", [h for h, _v, _h in tab] == ["(a) generated one", "(b) generated two"], [h for h, _v, _h in (tab or [])])
check("an ordinary table of numbers is not taken as settings", ar.settings_table(sheets["generated_one"]) is None and ar.classify("x", sheets["generated_one"]) == "xy")

rec, report = ar.build(str(WB), "generated")
figs = rec["figures"]; f = figs[0] if figs else {}
pans = f.get("panels") or []
check("one figure with both panels", len(figs) == 1 and len(pans) == 2 and all(p["type"] == "twin" for p in pans), [len(figs), len(pans)])
check("the sheets that only describe the figure are named", rec.get("side_sheets") == ["Labels", "Plot settings"], rec.get("side_sheets"))
a, b = (pans + [{}, {}])[:2]
check("panel letter and title from the column heading", a.get("letter") == "(a)" and a.get("title") == "generated one", (a.get("letter"), a.get("title")))
check("left and right curves with the colours of the settings", a["left"]["y"] == "TG" and a["left"]["color"] == "black" and a["right"]["y"] == "DTG" and a["right"]["color"] == "red")
check("legend texts from the notes of the settings", a["left"].get("label") == "Mass curve" and a["right"].get("label") == "Rate curve", (a["left"].get("label"), a["right"].get("label")))
check("ranges and tick steps of each panel", a.get("ylim") == [60.0, 108.0] and b.get("ylim") == [99.2, 100.35] and a.get("y2lim") == [-0.42, 0.06] and a.get("xstep") == 200.0 and b.get("y2step") == 0.001)
check("line width of the settings", a["left"].get("lw") == 2.0 and a["right"].get("lw") == 2.0)
check("the dashed line at the x of the settings, in its colour", a.get("vlines") == [{"x": 573.0, "color": "grey", "ls": "--"}], a.get("vlines"))
check("one x title, under the last panel only", "xtitle" not in a and b.get("xtitle") == "Temperature (°C)")
ta = (a.get("labels") or {}).get("texts") or []; tb = (b.get("labels") or {}).get("texts") or []
check("each panel gets its own texts (a text of no panel is not drawn)", len(ta) == 3 and len(tb) == 2, (len(ta), len(tb)))
head = next((t for t in ta if t["text"].startswith("Headline")), {}); step = next((t for t in ta if t["text"].startswith("Step")), {})
check("the workbook's own sentence centres its headline lines; others stand left of Text X", head.get("ha") == "center" and "ha" not in step, (head.get("ha"), step.get("ha")))
check("bold style and colour words are kept", head.get("bold") is True and head.get("color") == "red" and next(t for t in tb if t["text"].startswith("Step"))["color"] == "blue")
check("a text with an arrow: its tip in the units of the axis the row names", step.get("tip") == [850.0, -0.3] and step.get("tip_axis") == "right" and step.get("axis") == "left", step)
check("a line break in a text is kept", "\n" in step.get("text", ""))

# ------------------------------------------------------------------ listed in the app
items, lines = sp.load_file(str(WB))
kinds_listed = [i.kind for i in items]
check("the figure is listed first", items and items[0].kind == sp.COMPOSED_KIND, kinds_listed)
check("then the graph of each data sheet, not of the settings or text sheet", [str(i.name) for i in items[1:]] == ["generated_one", "generated_two"], [str(i.name) for i in items])
it = items[0]; it.build({}, None)
fig = sp.composed_draw(it.spec)
keyed = [x for x in fig.axes if getattr(x, "_pf_panel_key", None)]
check("two panels, each with a second y axis", len(keyed) == 2 and len(fig.axes) == 4, (len(keyed), len(fig.axes)))
ax0 = keyed[0]; twin = next(x for x in fig.axes if x is not ax0 and x.get_position().bounds == ax0.get_position().bounds)
check("left range as the settings say", tuple(round(v, 6) for v in ax0.get_ylim()) == (60.0, 108.0), ax0.get_ylim())
check("right range as the settings say", tuple(round(v, 6) for v in twin.get_ylim()) == (-0.42, 0.06), twin.get_ylim())
from matplotlib.colors import to_hex
check("the right curve, axis line and title are red", to_hex(twin.get_lines()[0].get_color()) == "#cc0000" and to_hex(twin.spines["right"].get_edgecolor()) == "#cc0000" and to_hex(twin.yaxis.label.get_color()) == "#cc0000")
check("the left curve is black", to_hex(ax0.get_lines()[0].get_color()) == "#000000")
yt = [round(v, 6) for v in ax0.get_yticks() if 60 <= v <= 108]
check("left ticks only up to the curve: the room for the texts above it has no numbers", yt == [60.0, 70.0, 80.0, 90.0, 100.0], yt)
y2 = [round(v, 6) for v in twin.get_yticks() if -0.42 <= v <= 0.06]
check("right ticks reach 0 over a rate curve just below it", y2[-1] == 0.0 and y2[0] == -0.4, y2)
import copy as _cp
def tips_of(spec_):
    f_ = sp.composed_draw(spec_); f_.canvas.draw()
    return [(t.get_text(), tuple(float(v) for v in t.xy)) for a_ in f_.axes for t in a_.texts if getattr(t, "arrow_patch", None) is not None]
moved = _cp.deepcopy(it.spec); pa_ = moved["composed"][2]["panels"][0]
tt_ = next(t for t in pa_["labels"]["texts"] if t.get("tip") is not None); tt_["tip"] = [838.0, -0.27]       # beside the dip (bottom at 850 °C, -0.3 %/°C)
got_ = dict(tips_of(moved))
k_ = next(k for k in got_ if k.startswith("Step of panel a"))
check("an arrow whose tip the sheet puts beside a DTG dip ends at the bottom of the dip", abs(got_[k_][0] - 850) <= 1.0 and abs(got_[k_][1] + 0.3) < 0.003, got_[k_])
kb_ = next(k for k in got_ if k.startswith("Step of panel b")); tb_ = np.arange(40, 1001, 1.0); tgb_ = curves(0.6, 600, 40)[1]
check("an arrow to the TG curve ends on the curve at its x", abs(got_[kb_][0] - 600) < 1e-6, got_[kb_])
pa_["snap_tips"] = False; got2_ = dict(tips_of(moved))
check("... and where a figure says snap_tips: false, the tip stays where the sheet says", abs(got2_[k_][0] - 838) < 1e-6 and abs(got2_[k_][1] + 0.27) < 1e-6, got2_[k_])
fig.canvas.draw()
two_line = [t for a_ in fig.axes for t in a_.texts if "\n" in t.get_text()]
check("a text of two lines: its lines start at one edge, at Text X (they were centred line by line on some computers)",
      two_line and all(getattr(t, "_multialignment", None) == "left" and t.get_ha() == "left" for t in two_line), [(t.get_text()[:12], t.get_ha(), getattr(t, "_multialignment", None)) for t in two_line])
lab2 = [t.get_text() for t in twin.get_yticklabels() if t.get_text()]
check("right tick numbers have the decimals of the step and a true minus sign", "0.0" in lab2 and "−0.1" in lab2, lab2)
b1 = keyed[1]; twin1 = next(x for x in fig.axes if x is not b1 and x.get_position().bounds == b1.get_position().bounds); fig.canvas.draw()
lab3 = [t.get_text() for t in twin1.get_yticklabels() if t.get_text()]
check("small steps keep their decimals (0.001 -> 0.000, -0.001)", "0.000" in lab3 and "−0.001" in lab3, lab3)
dashed = [ln for ln in ax0.get_lines() if ln.get_linestyle() == "--"]
check("the dashed line is drawn at its x", len(dashed) == 1 and float(dashed[0].get_xdata()[0]) == 573.0)
lg = twin.get_legend()
check("legend in the panel with both curves", lg is not None and [t.get_text() for t in lg.get_texts()] == ["Mass curve", "Rate curve"])
texts = [t for t in twin.texts]
check("the texts of the panel are drawn, the arrows too", len(texts) == 3 and sum(1 for t in texts if getattr(t, "arrow_patch", None) is not None) == 1, len(texts))
hd = next(t for t in texts if t.get_text().startswith("Headline"))
y_left = 104.0; y_on_right = -0.42 + (y_left - 60.0) / (108.0 - 60.0) * 0.48
check("a text given in left-axis units stands at that height", abs(hd.get_position()[1] - y_on_right) < 1e-9 and hd.get_ha() == "center", hd.get_position())
check("the title of the panel is its letter and name", ax0.get_title() == "(a) generated one", ax0.get_title())
check("the x title under the last panel only", ax0.get_xlabel() == "" and b1.get_xlabel() == "Temperature (°C)")
check("the page as Origin draws such a figure: 254 mm wide, so 2 pt curves are no heavier than in Origin", abs(fig.get_size_inches()[0] - 10.0) < 0.01 and abs(f.get("width_mm", 0) - 254) < 0.1, list(fig.get_size_inches()))
check("frame, tick numbers and titles at Origin's sizes (2.4 pt frame, 12.5 pt numbers, 17 pt axis titles, 19.5 pt panel titles)",
      abs(ax0.spines["left"].get_linewidth() - 2.4) < 1e-6 and abs(ax0.yaxis.label.get_fontsize() - 17.0) < 1e-6 and abs(ax0.title.get_fontsize() - 19.5) < 1e-6
      and abs(ax0.get_yticklabels()[0].get_fontsize() - 12.5) < 1e-6, (ax0.spines["left"].get_linewidth(), ax0.yaxis.label.get_fontsize(), ax0.title.get_fontsize()))
check("curves as wide as the settings say (2 pt)", abs(ax0.get_lines()[0].get_linewidth() - 2.0) < 1e-6, ax0.get_lines()[0].get_linewidth())
check("no notes: everything the settings ask for was found", not getattr(fig, "_pf_notes", []), getattr(fig, "_pf_notes", None))

# ------------------------------------------------------------------ texts on / off (like peak labels)
check("the figure has labels to switch", sp.has_peak_labels(it) and sp.composed_panel_labels(it, "(a)") == (True, True))
check("no zoomed part is offered for such a panel", sp.composed_zoomable(it, "(a)") == (None, False))
it.fmt = {"peak_labels": False}; it.build({}, None); f_off = sp.composed_draw(it.spec)
check("labels off: no text is drawn, curves and dashed line stay", sum(len(x.texts) for x in f_off.axes) == 0 and sum(len(x.get_lines()) for x in f_off.axes) == 6)
it.fmt = {"panels": {"(b)": {"show_labels": False}}}; it.build({}, None); f_b = sp.composed_draw(it.spec)
k_b = [x for x in f_b.axes if getattr(x, "_pf_panel_key", None)]
n_a = sum(len(x.texts) for x in f_b.axes if x.get_position().bounds == k_b[0].get_position().bounds); n_b = sum(len(x.texts) for x in f_b.axes if x.get_position().bounds == k_b[1].get_position().bounds)
check("labels off for one panel only", n_a == 3 and n_b == 0, (n_a, n_b))
it.fmt = {}; it.build({}, None)

# ------------------------------------------------------------------ Origin
R = OG.read_figure(fig)
check("Origin: four layers, every second one on the right axis linked to the one before", [L["right_axis"] for L in R["layers"]] == [False, True, False, True] and R["layers"][1].get("linked_to") == 1)
arrows = [a_ for L in R["layers"] for a_ in L["arrows"]]
check("Origin: the arrows of the texts are read", len(arrows) == 2, len(arrows))
a0 = R["layers"][1]["arrows"][0]
check("Origin: the arrow ends where the workbook points, on its curve (tip in the units of its layer)", abs(a0["x1"] - 850.0) < 1e-6 and abs(a0["y1"] - (-0.3)) < 1e-4, a0)
hd_o = next(t for t in R["layers"][1]["texts"] if t["text"].startswith("Headline"))
check("Origin: a text keeps its place in the units of its layer", abs(hd_o["y"] - y_on_right) < 1e-9 and hd_o["ha"] == "center")
import origin_plot_app as opa
d = opa.Driver(tempfile.mkdtemp(), lambda m: None, dry=True); g, diff = OG.send(d, fig, "generated_twin")
cmds = d.org.cmds
check("Origin: the head of every arrow is drawn as two short lines of its own (Origin showed lines without heads)",
      sum(1 for c in cmds if c.startswith("draw -n ops_arrow_") and "h1 -l" in c) == 2 and sum(1 for c in cmds if c.startswith("draw -n ops_arrow_") and "h2 -l" in c) == 2)
ar0 = next(a_ for L_ in R["layers"] for a_ in (L_.get("arrows") or []))
hd0 = OG._arrow_head(next(L_ for L_ in R["layers"] if L_.get("arrows")), R["page"][0], R["page"][1], ar0)
check("... the two head lines start behind the tip, one either side of the arrow", len(hd0) == 2 and all(min(ar0["x0"], ar0["x1"]) - 1 <= hx <= max(ar0["x0"], ar0["x1"]) + 1 for hx, _ in hd0) and hd0[0] != hd0[1], hd0)
check("Origin: each arrow is drawn as a line with an arrow head", sum(1 for c in cmds if c.startswith("draw -n ops_arrow_") and not re.match(r"draw -n ops_arrow_\d+_\d+h", c)) == 2 and any(c.endswith(".arrowEndShape=1;") for c in cmds))
check("Origin: the right axis is shown on the linked layers", any("layer.y.showAxes=2;" in c for c in cmds))
# what Origin was told, layer by layer (the picture from Origin had the right axis numbers on the left, every temperature twice, small y titles)
per = {}; cur = None
for c in cmds:
    if c.startswith("page.active="): cur = int(c.split("=")[1].rstrip(";"))
    elif cur is not None: per.setdefault(cur, []).append(c)
twin_l = [i for i, L in enumerate(R["layers"], 1) if L["right_axis"]]; host_l = [L["linked_to"] for L in R["layers"] if L["right_axis"]]
check("Origin: one right-axis layer per panel, linked to its panel", len(twin_l) == 3 and sorted(host_l) == [1, 2, 3] if len(R["layers"]) == 6 else len(twin_l) == len(host_l) > 0, (twin_l, host_l))
check("Origin: the numbers of the right axis are on the RIGHT ('showLabels=2', as the app's TGA / DTG graphs), never 'y2.showLabels'",
      all("layer.y.showLabels=2;" in per[i] for i in twin_l) and not any("y2.showLabels=1" in c for c in cmds), [c for c in per[twin_l[0]] if "showLabels" in c])
check("Origin: the right-axis layer shows no x numbers of its own (before, every temperature was written twice)", all("layer.x.showLabels=0;" in per[i] and "layer.x.showAxes=0;" in per[i] for i in twin_l))
check("Origin: the panel itself has no right side of its own (it comes from the right-axis layer, with that axis' ticks)", all("layer.y.showAxes=1;" in per[i] and "layer.y2.ticks=0;" in per[i] for i in set(host_l)))
check("Origin: the right axis numbers and line in red", all(any(c.startswith("layer.y.label.color=color(204,0,0)") for c in per[i]) for i in twin_l), [c for c in per[twin_l[0]] if "color" in c][:3])
fs = {}
for c in cmds:
    import re as _re
    m = _re.match(r'(T\d+)\.text\$="(.*)";$', c)
    if m: fs[m.group(1)] = [m.group(2)]
    m = _re.match(r"(T\d+)\.fsize=(\d+);$", c)
    if m and m.group(1) in fs: fs[m.group(1)].append(int(m.group(2)))
ysz = [v[1] for v in fs.values() if len(v) > 1 and (v[0] == "Mass (%)" or v[0].startswith("DTG (%"))]
check("Origin: 'Mass (%)' and the right axis title have the same size in every panel (17 pt; before, small where a panel had no x title)", len(ysz) >= 4 and len(set(ysz)) == 1, ysz)

# ------------------------------------------------------------------ a settings sheet whose data sheet is missing
wb2 = openpyxl.load_workbook(WB); P2 = wb2["Plot settings"]; P2.cell(row=2, column=2).value = "generated_missing"; P2.cell(row=2, column=3).value = "generated_missing_too"; W2 = D / "generated_twin_missing.xlsx"; wb2.save(W2)
rec2, rep2 = ar.build(str(W2), "generated")
check("a data sheet that is not there: no figure made from it, and the report says why", not any(p.get("type") == "twin" for f_ in rec2["figures"] for p in f_.get("panels") or []) and any("no panel of it could be drawn" in r_ for r_ in rep2), rep2[-3:])

print(f"\n{ok} passed, {fail} failed")
sys.exit(1 if fail else 0)
