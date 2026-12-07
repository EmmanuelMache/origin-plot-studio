"""
paper_figures.py - composed figures for a paper, drawn from a workbook by a recipe.

A recipe (a .json file in the folder figure_recipes, or one the assistant writes) says which sheets and
columns go into which panel and how they look. This module reads the numbers from the workbook exactly as
they are (nothing is edited, sorted or fitted) and writes every figure as PDF and as PNG (600 dpi).

    import paper_figures as pf
    report = pf.run("figures_workbook.xlsx", pf.load_recipe("my_figures"), "out_folder")

Panel types:  "xy" (lines / symbols, label sheets, shading, names at the curves)   "rietveld" (fit + difference +
Bragg tick rows + zoomed inset)   "bars" (grouped bars with hatch and overlaid points)   "legend" (a cell that
holds the legend and a note).   Columns are named exactly, or by {"contains": "..."} , or by position (0 = first).
A sheet or column that is not there is never guessed: the figure is still drawn without it and the report says so.
"""
import os, re, json, math

RECIPE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figure_recipes")
MM = 1 / 25.4


class Missing(Exception):
    pass


# ---------------------------------------------------------------------------------------------- reading
def norm(s):
    """Names are compared without case, spaces and punctuation; θ and 'theta' are the same."""
    t = str(s).lower().replace("θ", "theta").replace("°", "deg").replace("′", "'")
    return re.sub(r"[^a-z0-9']+", "", t)

def load_sheets(path):
    import pandas as pd
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        import workbook_cache                                    # parsed once per version of the file, not once per figure drawn from it
        return {str(k): v for k, v in workbook_cache.sheets(path).items()}
    if os.path.isdir(path): return {os.path.splitext(f)[0]: pd.read_csv(os.path.join(path, f)) for f in sorted(os.listdir(path)) if f.lower().endswith(".csv")}
    raise Missing(f"'{os.path.basename(path)}' is not an Excel workbook (.xlsx) or a folder of .csv sheets")

def app_data_dir():
    """%APPDATA%\\OriginPlotApp on Windows; ~/.config/OriginPlotApp elsewhere."""
    base = os.environ.get("APPDATA") if os.name == "nt" else None
    return os.path.join(base or os.path.join(os.path.expanduser("~"), ".config"), "OriginPlotApp")

def plugin_dirs():
    """Folders for your own additions (figure recipes as .json, phase files as .csv): next to the app, and in your user folder."""
    return [os.path.join(os.path.dirname(os.path.abspath(__file__)), "custom_plugins"), os.path.join(app_data_dir(), "custom_plugins")]

def load_plugins():
    """Look through the plugin folders. A file that cannot be used is reported, never fatal.
    Returns {"recipes": {name: path}, "phase_libraries": [path], "problems": ["file: why"]}."""
    out = {"recipes": {}, "phase_libraries": [], "problems": []}
    for d in plugin_dirs():
        if not os.path.isdir(d): continue
        for f in sorted(os.listdir(d)):
            p = os.path.join(d, f); ext = os.path.splitext(f)[1].lower()
            try:
                if ext == ".json":
                    with open(p, encoding="utf-8") as fh: r = json.load(fh)
                    if not isinstance(r, dict) or not isinstance(r.get("figures"), list) or not r["figures"] or not all(isinstance(g, dict) and isinstance(g.get("panels"), list) for g in r["figures"]):
                        raise ValueError('a figure recipe needs "figures": [{"name": ..., "panels": [...]}]')
                    out["recipes"][os.path.splitext(f)[0]] = p
                elif ext == ".csv":
                    with open(p, encoding="utf-8-sig", errors="replace") as fh: lines = [l for l in fh.read().splitlines() if l.strip()]
                    nums = [l for l in lines if len(re.findall(r"[-+]?\d+(?:[.,]\d+)?", l)) >= 2]
                    if len(nums) < 1: raise ValueError("a phase file needs lines with a position (d or 2theta) and an intensity")
                    out["phase_libraries"].append(p)
            except Exception as e: out["problems"].append(f"{p}: {str(e)[:160]}")
    return out

def recipes():
    """The recipes that come with the app, were put into figure_recipes, or lie in a plugin folder: {name: path}."""
    try: out = {os.path.splitext(f)[0]: os.path.join(RECIPE_DIR, f) for f in sorted(os.listdir(RECIPE_DIR)) if f.lower().endswith(".json")}
    except Exception: out = {}
    try:
        for k, v in load_plugins()["recipes"].items(): out.setdefault(k, v)
    except Exception: pass
    return out

def load_recipe(name_or_path):
    p = name_or_path if os.path.isfile(str(name_or_path)) else recipes().get(str(name_or_path))
    if not p:
        hit = [v for k, v in recipes().items() if norm(name_or_path) in norm(k)]
        if not hit: raise Missing(f"there is no recipe '{name_or_path}'. Recipes: " + (", ".join(recipes()) or "none"))
        p = hit[0]
    with open(p, encoding="utf-8") as f: return json.load(f)

def recipe_for(workbook_path):
    """The recipe whose 'workbook_hint' is in the name of the workbook, or None."""
    for k, p in recipes().items():
        try:
            r = load_recipe(p)
            if any(norm(h) in norm(os.path.basename(workbook_path)) for h in (r.get("workbook_hint") or [])): return k
        except Exception: pass
    return None


class Book:
    """The sheets of the workbook, with forgiving look-up of sheet and column names and a list of what was not found."""
    def __init__(self, sheets): self.sheets = sheets; self.notes = []
    def note(self, text):
        if text not in self.notes: self.notes.append(text)
    def sheet(self, name):
        if name in self.sheets: return self.sheets[name]
        n = norm(name); hit = [k for k in self.sheets if norm(k) == n]
        if hit: return self.sheets[hit[0]]
        raise Missing(f"sheet '{name}' is not in the workbook")
    def col(self, df, sel, sheet="", optional=False):
        """One column of a sheet as its real name. sel: a name, a position (0 = first, -1 = last) or {"contains": text or [texts]}."""
        cols = list(df.columns)
        try:
            if isinstance(sel, bool): raise Missing("bad column")
            if isinstance(sel, int): return cols[sel]
            if isinstance(sel, dict):
                want = sel.get("contains"); want = [want] if isinstance(want, str) else list(want or []); no = sel.get("not"); no = [no] if isinstance(no, str) else list(no or [])
                hit = [c for c in cols if all(norm(w) in norm(c) for w in want) and not any(norm(x) in norm(c) for x in no)]
                if hit: return hit[0]
                raise Missing(f"no column with {' + '.join(want)} in sheet '{sheet}' (columns: {', '.join(map(str, cols))})")
            if sel in cols: return sel
            n = norm(sel); hit = [c for c in cols if norm(c) == n] or [c for c in cols if n and n in norm(c)]
            if hit: return hit[0]
            raise Missing(f"column '{sel}' is not in sheet '{sheet}' (columns: {', '.join(map(str, cols))})")
        except (Missing, IndexError) as e:
            if optional: return None
            raise Missing(str(e) if isinstance(e, Missing) else f"sheet '{sheet}' has no column number {sel}")
    def xy(self, sheet, x, y):
        import pandas as pd
        df = self.sheet(sheet); cx, cy = self.col(df, x, sheet), self.col(df, y, sheet)
        d = pd.DataFrame({"x": pd.to_numeric(df[cx], errors="coerce"), "y": pd.to_numeric(df[cy], errors="coerce")}).dropna()
        return d["x"].to_numpy(), d["y"].to_numpy(), str(cy)


# ---------------------------------------------------------------------------------------------- style
def _style(recipe):
    st = {"font": "Arial", "axis_title": 8.5, "tick_label": 7.5, "letter": 8.5, "axis_lw": 1.0, "label_size": 6.0, "legend": 7.0, "leader": "#000000", "leader_lw": 0.4, "dpi": 600}      # black, and lines a little heavier: grey and hair-thin lines were hard to see
    st.update(recipe.get("style") or {}); return st

def _apply_axes(ax, st, p=None):
    p = p or {}
    for s in ax.spines.values(): s.set_linewidth(st["axis_lw"]); s.set_visible(True)
    ax.tick_params(direction="in", top=True, right=True, width=st["axis_lw"], length=3, labelsize=st["tick_label"])
    ax.grid(False); ax.set_facecolor("white")
    if p.get("xtitle") is not None: ax.set_xlabel(p["xtitle"], fontsize=st["axis_title"])
    if p.get("ytitle") is not None: ax.set_ylabel(p["ytitle"], fontsize=st["axis_title"])
    if p.get("xlim"): ax.set_xlim(*p["xlim"])
    if p.get("xticks") is not None: ax.set_xticks(p["xticks"])
    if p.get("xticklabels") is not None: ax.set_xticklabels(p["xticklabels"])
    if p.get("xreverse"):
        lo, hi = sorted(ax.get_xlim()); ax.set_xlim(hi, lo)
    if p.get("hide_yticklabels"): ax.set_yticklabels([]); ax.tick_params(axis="y", labelleft=False)

def _letter(ax, p, st):
    t = " ".join(str(v) for v in (p.get("letter"),) if v)
    if p.get("title"): ax.set_title((t + " " if t else "") + str(p["title"]), fontsize=st["axis_title"], loc="left", fontweight="bold", pad=3)
    elif t: ax.text(0.012, 0.965, t, transform=ax.transAxes, ha="left", va="top", fontsize=st["letter"], fontweight="bold", zorder=20)

def phase_of(name, phases):
    """The entry of the phase table that a column name or a letter means: {"letter", "name", "color"}."""
    n = norm(name); best = None
    for ph in phases or []:
        keys = [ph.get("name", "")] + list(ph.get("also") or [])
        if str(name).strip() == ph.get("letter"): return ph
        for k in keys:
            if k and norm(k) in n and (best is None or len(norm(k)) > best[0]): best = (len(norm(k)), ph)
    return best[1] if best else None


# ---------------------------------------------------------------------------------------------- pieces
def _series(ax, book, s, phases, drawn, st):
    """One entry of "series": a column, a list of columns, or "others" (every column except x)."""
    import pandas as pd
    df = book.sheet(s["sheet"]); cx = book.col(df, s.get("x", 0), s["sheet"]); ys = s.get("y", "others")
    if ys == "others": cols = [c for c in df.columns if c != cx and pd.to_numeric(df[c], errors="coerce").notna().any()]
    else:
        cols = []
        for y in (ys if isinstance(ys, list) else [ys]):
            c = book.col(df, y, s["sheet"], optional=bool(s.get("optional")))
            if c is not None: cols.append(c)
    out = []
    for c in cols:
        d = pd.DataFrame({"x": pd.to_numeric(df[cx], errors="coerce"), "y": pd.to_numeric(df[c], errors="coerce")}).dropna()
        if d.empty: continue
        ph = phase_of(c, phases) if s.get("phase_colors") else None
        col = (ph or {}).get("color") or s.get("color", "#000000"); lw = (s.get("lw_by", {}) or {}).get((ph or {}).get("name", ""), s.get("lw", 0.8))
        kind = s.get("kind", "line"); mk = s.get("marker", "o"); ms = s.get("ms", 3.2); filled = s.get("filled", True)
        kw = dict(color=col, zorder=s.get("z", 3))
        if kind == "markers": ax.plot(d.x, d.y, linestyle="none", marker=mk, ms=ms, mfc=col if filled else "none", mec=col, mew=s.get("mew", 0.45), **kw)
        elif kind == "line+markers": ax.plot(d.x, d.y, linestyle=s.get("ls", "-"), lw=lw, marker=mk, ms=ms, mfc=col if filled else "white", mec=col, mew=s.get("mew", 0.8), **kw)
        else: ax.plot(d.x, d.y, linestyle=s.get("ls", "-"), lw=lw, **kw)
        lab = s.get("label") or ((ph or {}).get("name") if ph else str(c))
        drawn.append({"label": lab, "color": col, "kind": kind, "ls": s.get("ls", "-"), "lw": lw, "marker": mk, "filled": filled, "ms": ms})
        out.append((d.x.to_numpy(), d.y.to_numpy()))
    return out

def label_spec(p, recipe=None):
    """Where the peak labels of one panel come from: its own label sheet(s) ('labels'), or - for a fit panel planned
    without labels - the label sheet the other fit panels of the workbook use, read for THIS panel's sample (its
    title). None when the workbook has no labels for it. Nothing is invented: only rows of a label sheet are drawn."""
    own = p.get("labels")
    if own: return own
    if p.get("type") != "rietveld" or not p.get("title") or not recipe: return None
    for f in recipe.get("figures") or []:
        for q in f.get("panels") or []:
            l_ = q.get("labels")
            if q.get("type") == "rietveld" and isinstance(l_, dict) and l_.get("sheet") and l_.get("sample"):
                return {**l_, "sample": p["title"]}
    return None


def _same_sample(w, v):
    """A label row belongs to a sample: the same name, or one is the beginning of the other (both normalised)."""
    return w == v or (len(w) > 1 and (v.startswith(w) or w.startswith(v) and len(v) > 1))


def label_has_rows(sheets, spec):
    """True when the label sheet of 'spec' is in the workbook and has at least one row for its sample."""
    try:
        book = Book(sheets); df = book.sheet(spec["sheet"]); csm = book.col(df, "Sample", spec["sheet"], optional=True)
        if not spec.get("sample") or csm is None: return len(df) > 0
        want = [norm(w) for w in ([spec["sample"]] if isinstance(spec["sample"], str) else spec["sample"])]
        return bool(df[csm].map(lambda v: any(_same_sample(w, norm(v)) for w in want)).any())
    except Exception: return False


def _zoom_labels(ins, book, lspec, st, fig, caption, tag):
    """The labels of a panel also in its zoomed part: every label row whose peak lies inside the zoom range, set on its
    peak as the zoom shows it (the 'Peak top' column; the label height when there is none), a little smaller, clear of
    the curves, of each other and of the caption. Same rows, same colours, same switch as the labels of the panel."""
    import numpy as np
    curves = []
    for l_ in ins.get_lines():
        x_ = np.asarray(l_.get_xdata(), float); y_ = np.asarray(l_.get_ydata(), float)
        if len(x_) > 3: curves.append((x_, y_))
    if not curves: return 0
    try:                                          # room above the highest peak for a label or two and the caption: the curves move down a little
        x0, x1 = sorted(ins.get_xlim()); lo, hi = ins.get_ylim()
        hm = max(float(np.nanmax(y_[(x_ >= x0) & (x_ <= x1)])) for x_, y_ in curves if ((x_ >= x0) & (x_ <= x1)).any())
        if hm > lo: ins.set_ylim(lo, max(hi, hm + 0.62 * (hm - lo)))
    except Exception: pass
    n = 0
    for spec in (lspec if isinstance(lspec, list) else [lspec]):
        if not spec: continue
        try:
            df = book.sheet(spec["sheet"]); top = book.col(df, {"contains": "peak top"}, spec["sheet"], optional=True)
            z = dict(spec, size=max(4.5, st["label_size"] - 1.0), collide_with="all", _ylim_fixed=False)
            if top is not None: z["y"] = top
            n += _labels(ins, book, z, curves, st, fig, obstacles=[caption] if caption is not None else ()) or 0
        except Missing as e: book.note(f"{tag}: labels of the zoomed part not drawn, {e}")
    if n and caption is not None:                 # a label still touching the caption (labels stacked on one peak): the curves go a little lower
        for _ in range(6):
            r_ = fig.canvas.get_renderer(); cb = caption.get_window_extent(r_); gap = 0.35 * cb.height      # text sizes need the renderer, not a drawing of the whole page     # a small gap under the caption: the page is fitted together afterwards
            if not any(t is not caption and t.get_text().strip() and (lambda b_: b_.x1 > cb.x0 and b_.x0 < cb.x1 and b_.y1 > cb.y0 - gap)(t.get_window_extent(r_)) for t in ins.texts): break
            lo, hi = ins.get_ylim(); ins.set_ylim(lo, hi + 0.12 * (hi - lo))
    return n


def _labels(ax, book, spec, curves, st, fig, obstacles=()):
    """Peak labels from a label sheet: text at (2θ, label height), in its own colour, with a thin leader when it is staggered.
    Afterwards no label may sit on a curve or on another label: such a label goes up, step by step, and keeps its colour."""
    import numpy as np, pandas as pd
    if not spec: return 0
    sheet = spec["sheet"]; df = book.sheet(sheet)
    cl = book.col(df, spec.get("text", "Label"), sheet); cxx = book.col(df, spec.get("x", {"contains": "2theta", "not": ["height", "top"]}), sheet); cy = book.col(df, spec.get("y", {"contains": "label height"}), sheet)
    cc = book.col(df, spec.get("color", {"contains": "colour"}), sheet, optional=True) or book.col(df, {"contains": "color"}, sheet, optional=True)
    cs = book.col(df, {"contains": "stagger"}, sheet, optional=True); ct = book.col(df, {"contains": "peak top"}, sheet, optional=True); csm = book.col(df, "Sample", sheet, optional=True)
    rows = df
    if spec.get("sample") and csm is not None:
        want = [norm(w) for w in ([spec["sample"]] if isinstance(spec["sample"], str) else spec["sample"])]
        keep = df[csm].map(lambda v: any(_same_sample(w, norm(v)) for w in want)); rows = df[keep]
        if rows.empty: book.note(f"sheet '{sheet}': no rows with Sample = {spec['sample']} (it holds: {', '.join(sorted(set(map(str, df[csm].dropna()))))[:120]})")
    x0, x1 = sorted(ax.get_xlim()); size = spec.get("size", st["label_size"]); placed = []
    for _, r in rows.iterrows():
        try: x, y = float(r[cxx]), float(r[cy])
        except Exception: continue
        if not (x0 <= x <= x1) or str(r[cl]).strip() in ("", "nan") or not math.isfinite(y): continue
        col = str(r[cc]).strip() if cc is not None and str(r[cc]).strip().startswith("#") else "#000000"
        try: stag = float(r[cs]) if cs is not None else 0.0
        except Exception: stag = 0.0
        stag = stag if math.isfinite(stag) else 0.0
        try: top = float(r[ct]) if ct is not None else None
        except Exception: top = None
        if top is not None and not math.isfinite(top): top = None
        t = ax.text(x, y, str(r[cl]).strip(), ha="center", va="bottom", fontsize=size, fontweight="bold", color=col, zorder=12, clip_on=True)
        placed.append({"t": t, "x": x, "y": y, "top": top, "leader": stag > 0, "moved": False, "text": str(r[cl]).strip()})
    if not placed: return 0
    ylo, yhi = sorted(ax.get_ylim()); span = (yhi - ylo) or 1.0
    def local_max(cx_, cy_, x, w):
        m = (cx_ >= x - w) & (cx_ <= x + w)
        return float(np.nanmax(cy_[m])) if m.any() else None
    mode = spec.get("collide_with", "all")
    w_ = 0.004 * (x1 - x0)
    for pl in placed:                                      # the curve a label belongs to: its peak top (or the label height) is closest above that curve
        ref = pl["top"] if pl["top"] is not None else pl["y"]; best = None
        for k, (cxs, cys) in enumerate(curves):
            lm = local_max(cxs, cys, pl["x"], w_)
            if lm is None: continue
            gap = ref - lm
            score = abs(gap) if gap >= -0.02 * span else abs(gap) * 10          # a label never belongs to a curve that runs above it
            if best is None or score < best[0]: best = (score, k)
        pl["own"] = best[1] if best else None
    ax.get_xlim(); ax.get_ylim()                           # the axis ranges as they will be drawn; text sizes need the renderer only - drawing the whole page for each panel took seconds for a figure of six fits
    rend = fig.canvas.get_renderer(); inv = ax.transData.inverted(); step = 0.045 * span
    def box(t):
        b = t.get_window_extent(rend); (ax0, ay0), (ax1, ay1) = inv.transform((b.x0, b.y0)), inv.transform((b.x1, b.y1)); return [min(ax0, ax1), min(ay0, ay1), max(ax0, ax1), max(ay0, ay1)]
    boxes = [box(o) for o in obstacles]                    # e.g. the sample names of a stack: a label never hides under them
    moved = 0
    for pl in placed:                                      # a label at the edge of the panel is turned inwards, never cut
        b = box(pl["t"])
        if b[0] < x0: pl["t"].set_ha("left"); pl["t"].set_x(max(pl["x"] - 0.002 * (x1 - x0), x0 + 0.002 * (x1 - x0)))
        elif b[2] > x1: pl["t"].set_ha("right"); pl["t"].set_x(min(pl["x"] + 0.002 * (x1 - x0), x1 - 0.002 * (x1 - x0)))
    for pl in sorted(placed, key=lambda q: (q["y"], q["x"])):
        b = box(pl["t"])
        test = [] if mode == "none" else ([curves[pl["own"]]] if mode == "own" and pl["own"] is not None else curves)
        for (cxs, cys) in test:                            # not on its curve: at least a little above the highest point under the text
            m = (cxs >= b[0]) & (cxs <= b[2])
            if m.any():
                hi_ = float(np.nanmax(cys[m]))
                if b[1] < hi_ + 0.008 * span:
                    d = hi_ + 0.012 * span - b[1]; b[1] += d; b[3] += d; pl["lift"] = True
                    if d > 0.02 * span or mode == "all": pl["moved"] = True      # 'own': a nudge of a hair is not a move (no leader, no note); 'all': as before
        for _ in range(12):                                # not on another label
            if not any(not (b[2] < o[0] or b[0] > o[2] or b[3] < o[1] or b[1] > o[3]) for o in boxes): break
            b[1] += step; b[3] += step; pl["moved"] = True
        if pl["moved"] or pl.get("lift"): pl["t"].set_y(b[1]); moved += bool(pl["moved"])
        boxes.append(b); pl["yy"] = b[1]; pl["box"] = b
        if (pl["leader"] or pl["moved"]) and pl["top"] is not None and b[1] > pl["top"]:
            ax.plot([pl["x"], pl["x"]], [pl["top"], b[1]], color=st["leader"], lw=st["leader_lw"], zorder=11, solid_capstyle="butt")
    if moved: book.note(f"{moved} label(s) from '{sheet}' were moved up to keep them clear of a curve or of another label (same colour, with a leader line).")
    top_needed = max(pl["box"][3] for pl in placed)
    if top_needed > yhi:                                   # room for every label: the axis grows unless the recipe fixed the y range
        if spec.get("_ylim_fixed"):
            cut = [pl["text"] for pl in placed if pl["box"][3] > yhi]
            book.note(f"{len(cut)} label(s) from '{sheet}' lie above the fixed y range and are cut: {', '.join(cut[:8])}. Raise 'ylim' in the recipe.")
        else:
            ax.set_ylim(ylo, top_needed + 0.02 * span)
    return len(placed)

def _names_left(ax, curves, names, st, size=None):
    """The name of each pattern of a stack at the left of its baseline: names from the top pattern down."""
    import numpy as np
    if not names or not curves: return []
    x0, x1 = sorted(ax.get_xlim()); base = []
    for cx, cy in curves:
        m = (cx >= x0) & (cx <= x0 + 0.12 * (x1 - x0)); seg = cy[m] if m.any() else cy
        base.append(float(np.nanpercentile(seg, 20)))
    order = sorted(range(len(curves)), key=lambda i: -base[i]); ylo, yhi = sorted(ax.get_ylim()); out = []
    for nm, i in zip(names, order):
        out.append(ax.text(x0 + 0.012 * (x1 - x0), base[i] + 0.012 * (yhi - ylo), nm, ha="left", va="bottom", fontsize=size or st["tick_label"] - 1, zorder=10, bbox=dict(facecolor="white", edgecolor="none", pad=0.6, alpha=0.85)))
    return out

def _ylim(ax, p, curves):
    import numpy as np
    if p.get("ylim"): ax.set_ylim(*p["ylim"]); return
    x0, x1 = sorted(ax.get_xlim()); tops = [float(np.nanmax(cy[(cx >= x0) & (cx <= x1)])) for cx, cy in curves if ((cx >= x0) & (cx <= x1)).any()]
    if p.get("ymax_factor") and tops:
        lows = [float(np.nanmin(cy[(cx >= x0) & (cx <= x1)])) for cx, cy in curves if ((cx >= x0) & (cx <= x1)).any()]
        lo = 0.0 if p.get("yfrom0", True) else min(lows); ax.set_ylim(min(lo, min(lows)) if min(lows) < 0 else lo, p["ymax_factor"] * max(tops))
    elif p.get("yfrom0") and tops: ax.set_ylim(0, max(tops) * 1.12 if max(tops) > 0 else 1)

def _panel_xy(fig, ax, book, p, recipe, st, drawn):
    if p.get("layout_mode") == "stacked_offset": return _panel_stacked(fig, ax, book, p, recipe, st, drawn)
    _apply_axes(ax, st, {k: p.get(k) for k in ("xlim",)}); curves = []
    for s in p.get("series") or []:
        try: curves += _series(ax, book, s, recipe.get("phases"), drawn, st)
        except Missing as e: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: {e}")
    _apply_axes(ax, st, p)
    if p.get("xreverse"): pass
    _ylim(ax, p, curves)
    if p.get("shade"): ax.axvspan(p["shade"][0], p["shade"][1], color="#000000", alpha=p.get("shade_alpha", 0.13), lw=0, zorder=0)
    obst = _names_left(ax, curves, p.get("names_left"), st) or []
    ins = cap = None
    if p.get("zoom_add") and p.get("zoom_xlim") and p.get("zoom") is not False:      # a zoomed part you added to this pattern panel
        ins, cap = _xy_zoom(ax, p, st)
        if ins is not None: obst = list(obst) + [ins]                                 # a label of the panel never hides under it
    lspecs = [s_ for s_ in ((p.get("labels") if isinstance(p.get("labels"), list) else [p.get("labels")]) if p.get("show_labels", True) else []) if s_]      # 'Peak labels' off for this panel: none drawn
    for spec in lspecs:
        try: _labels(ax, book, dict(spec, _ylim_fixed=bool(p.get("ylim")), collide_with=spec.get("collide_with", "own" if p.get("names_left") else "all")), curves, st, fig, obst)
        except Missing as e: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: labels not drawn, {e}")
    if ins is not None and lspecs and p.get("zoom_labels", True): _zoom_labels(ins, book, lspecs, st, fig, cap, f"{p.get('_fig', '')} {p.get('letter', '')}")
    _letter(ax, p, st)


NAMED_COLOURS = {"red": "#CC0000", "grey": "#808080", "gray": "#808080", "black": "#000000", "blue": "#0072B2", "green": "#009E73",
                 "orange": "#E69F00", "purple": "#CC79A7"}        # the words a settings or label sheet uses for a colour (red: the red of the fits)


def colour(v, default="#000000"):
    """A colour written in a sheet ('red', 'grey', '#C00000') as #rrggbb; 'default' when it is empty or not a colour."""
    s = str(v if v is not None else "").strip().lower()
    if not s or s == "nan": return default
    if re.fullmatch(r"#[0-9a-f]{6}", s): return s
    if s in NAMED_COLOURS: return NAMED_COLOURS[s]
    try:
        from matplotlib.colors import to_hex
        return to_hex(s)
    except Exception: return default


def step_ticks(lo, hi, step, top=None):
    """The multiples of 'step' between lo and hi; with 'top' (the highest point of the curves), none above it: the room
    left above the curves for the texts carries no numbers."""
    import math as _m
    try: lo, hi, step = float(lo), float(hi), abs(float(step))
    except Exception: return None
    if not step > 0 or not hi > lo or (hi - lo) / step > 200: return None
    if top is not None: hi = min(hi, float(top) + 0.45 * step)          # a tick less than half a step above the highest point still counts (0 over a curve that stays just below it)
    out = []; k = _m.ceil(lo / step - 1e-9)
    while k * step <= hi + 1e-9 * step and len(out) < 201:
        out.append(round(k * step, 12)); k += 1
    return out


def _step_format(step):
    """Tick numbers with as many decimals as the step has (0.0005 -> 0.0010), and a true minus sign."""
    from matplotlib.ticker import FuncFormatter
    s = f"{abs(float(step)):.10f}".rstrip("0"); d = len(s.split(".")[1]) if "." in s else 0
    def fmt(v, _pos=None):
        if abs(v) < abs(float(step)) * 1e-6: v = 0.0
        return f"{v:.{d}f}".replace("-", "−")
    return FuncFormatter(fmt)


def _panel_twin(fig, ax, book, p, recipe, st, drawn):
    """One panel with two y axes: a curve on the left axis and one on the right axis (in its own colour: axis, numbers and
    title), against the same x - e.g. TG (mass) on the left and DTG on the right. Ranges, tick steps, a dashed line at a
    given x, the legend in the panel and the texts (with or without an arrow, each placed in the units of the axis its row
    names) all come from the workbook. Peak labels off: the texts are not drawn."""
    import numpy as np
    from matplotlib.ticker import FixedLocator, MultipleLocator
    from matplotlib.lines import Line2D
    L = p.get("left") or {}; R = p.get("right") or {}; fs_t = st["tick_label"]; bold = "bold"
    ax2 = ax.twinx() if R else None
    for a in [ax] + ([ax2] if ax2 is not None else []):
        for s in a.spines.values(): s.set_linewidth(st["axis_lw"])
        a.grid(False)
    ax.set_facecolor("white")
    tw, tl = st.get("tick_w", st["axis_lw"]), st.get("tick_len", 4)
    ax.tick_params(direction="out", top=False, right=False, width=tw, length=tl, labelsize=fs_t)
    curves = {}; handles = []
    for side, s, a in (("left", L, ax), ("right", R, ax2)):
        if not s or a is None: continue
        try: x, y, cy = book.xy(s["sheet"], s.get("x", 0), s["y"])
        except Missing as e: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: {e}"); continue
        if len(x) == 0: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: column '{s['y']}' of '{s['sheet']}' has no numbers"); continue
        c = colour(s.get("color"), "#000000" if side == "left" else "#CC0000"); lw = float(s.get("lw", 1.5))
        a.plot(x, y, color=c, lw=lw, ls=s.get("ls", "-"), zorder=3, solid_capstyle="round")
        curves[side] = (np.asarray(x, float), np.asarray(y, float))
        lab = s.get("label") or str(cy)
        handles.append(Line2D([], [], color=c, lw=lw, label=lab)); drawn.append({"label": lab, "color": c, "kind": "line", "ls": "-", "lw": lw})
    if p.get("xlim"): ax.set_xlim(*p["xlim"])
    x0, x1 = sorted(ax.get_xlim())
    def _top(side):
        if side not in curves: return None
        cx, cy = curves[side]; m = (cx >= x0) & (cx <= x1)
        return float(np.nanmax(cy[m])) if m.any() else None
    if p.get("xstep"):
        ax.xaxis.set_major_locator(MultipleLocator(float(p["xstep"]))); ax.xaxis.set_major_formatter(_step_format(p["xstep"]))
    for side, a, lim, stp in (("left", ax, p.get("ylim"), p.get("ystep")), ("right", ax2, p.get("y2lim"), p.get("y2step"))):
        if a is None: continue
        if lim: a.set_ylim(*lim)
        if stp:
            lo, hi = sorted(a.get_ylim()); tk = step_ticks(lo, hi, stp, _top(side) if p.get("ticks_to_data") else None)
            if tk: a.yaxis.set_major_locator(FixedLocator(tk)); a.yaxis.set_major_formatter(_step_format(stp))
    rc = colour(R.get("color"), "#CC0000") if R else None
    if ax2 is not None:
        ax2.tick_params(direction="out", left=False, right=True, top=False, width=tw, length=tl, labelsize=fs_t, colors=rc)
        ax2.spines["right"].set_color(rc); ax.spines["right"].set_visible(False)
        for sp_ in ("left", "top", "bottom"): ax2.spines[sp_].set_visible(False)
        if p.get("y2title"): ax2.set_ylabel(p["y2title"], fontsize=st["axis_title"], color=rc, fontweight=bold)
    if p.get("ytitle"): ax.set_ylabel(p["ytitle"], fontsize=st["axis_title"], fontweight=bold)
    if p.get("xtitle"): ax.set_xlabel(p["xtitle"], fontsize=st["axis_title"], fontweight=bold)
    for a in [ax] + ([ax2] if ax2 is not None else []):
        for t in a.get_xticklabels() + a.get_yticklabels(): t.set_fontweight(bold)
    for v in p.get("vlines") or []:
        try: ax.axvline(float(v["x"]), color=colour(v.get("color"), "#808080"), ls=v.get("ls", "--"), lw=float(v.get("lw", st.get("vline_lw", 1.2))), zorder=1)
        except Exception: pass
    top_ax = ax2 if ax2 is not None else ax
    if handles:
        top_ax.legend(handles=handles, loc=p.get("legend_loc", "lower left"), frameon=False, fontsize=st["legend"], handlelength=2.4, borderaxespad=0.6)
    lab = p.get("labels") if isinstance(p.get("labels"), dict) else {}
    if p.get("show_labels", True):
        (l0, l1), (r0, r1) = ax.get_ylim(), (ax2.get_ylim() if ax2 is not None else ax.get_ylim())
        def on_top(side, y):                                 # a height in the units of its axis -> in the units of the axes the texts stand on (the upper one): one place, also for Origin
            y = float(y)
            if ax2 is None or side == "right" or l1 == l0: return y
            return r0 + (y - l0) / (l1 - l0) * (r1 - r0)
        def snap_tip(side, tx, ty):
            """The arrow ends ON its curve: a tip on the right axis (DTG) goes to the bottom (or top) of the dip (peak)
            within 3 % of the x range, a tip on the left axis (TG) onto the curve at its x - when the sheet's point is
            near (15 % / 10 % of the axis). A sheet's tip beside the dip (e.g. 136 °C for a dip at 129 °C) pointed past it."""
            side = "right" if side == "right" and "right" in curves else "left"
            if side not in curves: return tx, ty
            cx, cy = curves[side]; ok = np.isfinite(cx) & np.isfinite(cy); cx, cy = cx[ok], cy[ok]
            if len(cx) < 5: return tx, ty
            o = np.argsort(cx); cx, cy = cx[o], cy[o]
            lo, hi = (r0, r1) if side == "right" else (l0, l1); span = abs(hi - lo) or 1.0
            if side == "right":
                w = 0.03 * abs(x1 - x0); m = np.where((cx >= tx - w) & (cx <= tx + w))[0]
                if len(m) >= 5:
                    best = None
                    for k in (m[np.argmin(cy[m])], m[np.argmax(cy[m])]):
                        if k in (m[0], m[-1]): continue                         # at the edge of the window: not a dip or a peak here
                        if abs(cy[k] - ty) <= 0.15 * span and (best is None or abs(cy[k] - ty) < abs(cy[best] - ty)): best = k
                    if best is not None: return float(cx[best]), float(cy[best])
            if cx[0] <= tx <= cx[-1]:
                yc = float(np.interp(tx, cx, cy))
                if abs(yc - ty) <= 0.10 * span: return tx, yc
            return tx, ty
        for t in lab.get("texts") or []:
            try:
                kw = dict(fontsize=t.get("size", st.get("bold_label", st["label_size"]) if t.get("bold") else st["label_size"]), color=colour(t.get("color"), "#000000"), ha=t.get("ha", "left"), va="center",
                          fontweight="bold" if t.get("bold") else "normal", linespacing=1.15, zorder=12, annotation_clip=False,
                          multialignment="left")          # a text of two lines stands where the sheet says, its lines starting at one edge (as the reference figure): centring each line on its own looked wrong
                xy_t = (float(t["x"]), on_top(t.get("axis", "left"), t["y"]))
                if t.get("tip") is not None:
                    sx_, sy_ = snap_tip(t.get("tip_axis", "left"), float(t["tip"][0]), float(t["tip"][1])) if p.get("snap_tips", True) else (float(t["tip"][0]), float(t["tip"][1]))
                    tip = (sx_, on_top(t.get("tip_axis", "left"), sy_))
                    top_ax.annotate(t["text"], xy=tip, xytext=xy_t, arrowprops=dict(arrowstyle="->", color=kw["color"], lw=st.get("arrow_lw", 1.1), shrinkA=3, shrinkB=0, mutation_scale=st.get("arrow_head", 10)), **kw)
                else:
                    top_ax.annotate(t["text"], xy=xy_t, **kw)
            except Exception as e: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: a text was not drawn ({str(e)[:60]})")
    t_ = " ".join(str(v) for v in (p.get("letter"), p.get("title")) if v)
    if t_: ax.set_title(t_, fontsize=st.get("title", st["axis_title"] + 1.5), loc="center", fontweight=bold, pad=5)


def _xy_zoom(ax, p, st):
    """The zoomed part of a pattern panel: the same curves between zoom_xlim, in an inset at the top right, with the
    caption the fit panels have. Returns (inset, caption) or (None, None) when no curve reaches into the range."""
    import numpy as np
    zr = sorted(float(v) for v in p["zoom_xlim"][:2]); ins = ax.inset_axes(p.get("inset", [0.60, 0.50, 0.38, 0.46])); _apply_axes(ins, st)
    ins.tick_params(labelsize=st["tick_label"] - 1.5, length=2); vis = []
    for ln in list(ax.lines):
        x_ = np.asarray(ln.get_xdata(), float); y_ = np.asarray(ln.get_ydata(), float)
        if len(x_) <= 3 or str(ln.get_label()).startswith("_lead"): continue
        m = (x_ >= zr[0]) & (x_ <= zr[1])
        if m.sum() < 3: continue
        ins.plot(x_, y_, color=ln.get_color(), lw=ln.get_linewidth(), ls=ln.get_linestyle(), zorder=3); vis.append(y_[m])
    if not vis: ins.remove(); return None, None
    ins.set_xlim(*zr); v = np.concatenate(vis); lo_, hi_ = float(np.nanmin(v)), float(np.nanmax(v))
    ins.set_ylim(lo_ - 0.05 * (hi_ - lo_), hi_ + float(p.get("inset_headroom", 0.22)) * (hi_ - lo_))
    ins.set_yticklabels([]); ins.tick_params(axis="y", labelleft=False)
    cap = ins.text(0.5, 0.97, p.get("zoom_text", "Zoom of shaded region"), transform=ins.transAxes, ha="center", va="top", fontsize=st["tick_label"] - 2)
    return ins, cap

OKABE_ITO = ["#000000", "#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#7F7F7F"]          # safe for colour-blind readers

def draw_stacked(ax, traces, offset_mode="auto_percent", offset_value=None, palette=None, guides=(), xlim=None, label_size=8.0, lw=0.8, reverse=False):
    """Traces one above the other on common axes (a waterfall). traces: [(label, x, y)], the first at the bottom.
    offset_mode "auto_percent": every trace is lifted by offset_value % (default 100) of the tallest trace;
    "fixed_value": by offset_value in the unit of y. The name of each trace stands at its right end, outside the axes; there is no legend box.
    guides: x positions (or (x, text)) of thin vertical lines through all traces, for peaks they share. Returns the step used."""
    import numpy as np
    traces = [(str(l), np.asarray(x, float), np.asarray(y, float)) for l, x, y in traces]
    if not traces: raise Missing("there is no trace to stack")
    if offset_mode not in ("auto_percent", "fixed_value"): raise Missing('offset_mode must be "auto_percent" or "fixed_value"')
    if xlim: traces = [(l, x[(x >= min(xlim)) & (x <= max(xlim))], y[(x >= min(xlim)) & (x <= max(xlim))]) for l, x, y in traces]
    span = max(float(np.nanmax(y) - np.nanmin(y)) for _, _, y in traces if y.size)
    if offset_mode == "fixed_value":
        if offset_value is None: raise Missing('offset_mode "fixed_value" needs offset_value')
        step = float(offset_value)
    else: step = (100.0 if offset_value is None else float(offset_value)) / 100.0 * span
    pal = list(palette or OKABE_ITO); top = 0.0
    for k, (label, x, y) in enumerate(traces):
        if not y.size: continue
        col = pal[k % len(pal)]; yy = y - float(np.nanmin(y)) + k * step; ax.plot(x, yy, color=col, lw=lw, zorder=3 + k); top = max(top, float(np.nanmax(yy)))
        i = int(np.argmin(x)) if reverse else int(np.argmax(x)); n = max(1, x.size // 40)        # the name stands at the right-hand end as drawn
        base = float(np.nanmedian(yy[np.argsort(x)[:n]] if reverse else yy[np.argsort(x)[-n:]]))
        ax.annotate(label, xy=(float(x[i]), base), xytext=(5, 0), textcoords="offset points", ha="left", va="center", fontsize=label_size, color=col, annotation_clip=False)
    for g in guides or ():
        gx, gt = (g[0], g[1]) if isinstance(g, (list, tuple)) else (g, "")
        ax.axvline(float(gx), color="#000000", lw=0.4, ls=(0, (4, 3)), zorder=1)
        if gt: ax.annotate(str(gt), xy=(float(gx), 1.0), xycoords=("data", "axes fraction"), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom", fontsize=label_size - 1, color="#000000", annotation_clip=False)
    ax.set_ylim(-0.03 * max(top, 1e-9), top * 1.04 if top > 0 else 1); ax.set_yticks([])
    if xlim: ax.set_xlim(*xlim)
    else: ax.set_xlim(min(float(np.nanmin(x)) for _, x, _ in traces if x.size), max(float(np.nanmax(x)) for _, x, _ in traces if x.size))
    if reverse:
        lo, hi = sorted(ax.get_xlim()); ax.set_xlim(hi, lo)
    return step

def _panel_stacked(fig, ax, book, p, recipe, st, drawn):
    """A recipe panel with "layout_mode": "stacked_offset": its series become stacked traces."""
    import pandas as pd
    traces = []
    for s in p.get("series") or []:
        try:
            df = book.sheet(s["sheet"]); cx = book.col(df, s.get("x", 0), s["sheet"]); ys = s.get("y", "others")
            cols = [c for c in df.columns if c != cx and pd.to_numeric(df[c], errors="coerce").notna().any()] if ys == "others" else [book.col(df, y, s["sheet"]) for y in (ys if isinstance(ys, list) else [ys])]
            for c in cols:
                d = pd.DataFrame({"x": pd.to_numeric(df[cx], errors="coerce"), "y": pd.to_numeric(df[c], errors="coerce")}).dropna()
                if not d.empty: traces.append((s.get("label") if (s.get("label") and len(cols) == 1) else str(c), d.x.to_numpy(), d.y.to_numpy()))
        except Missing as e: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: {e}")
    _apply_axes(ax, st, {k: p.get(k) for k in ("xtitle", "ytitle")})
    draw_stacked(ax, traces, p.get("offset_mode", "auto_percent"), p.get("offset_value"), p.get("palette"), p.get("shared_peak_guides") or (), p.get("xlim"), st["tick_label"], p.get("lw", 0.8), reverse=bool(p.get("xreverse")))
    ax.spines["right"].set_visible(False); ax.spines["top"].set_visible(False); ax.tick_params(top=False, right=False); _letter(ax, p, st)

def _panel_bars(fig, ax, book, p, recipe, st, drawn):
    import numpy as np, pandas as pd
    df = book.sheet(p["sheet"]); n = len(df); bars = p.get("bars") or []; k = len(bars); w = 0.8 / max(1, k); xs = np.arange(n)
    for j, b in enumerate(bars):
        c = book.col(df, b["column"], p["sheet"]); v = pd.to_numeric(df[c], errors="coerce").fillna(0).to_numpy(); xo = xs - 0.4 + w * (j + 0.5)
        err = None
        if b.get("error") is not None:                     # error bars from a column of the sheet (SD, error ...)
            ce = book.col(df, b["error"], p["sheet"], optional=True)
            if ce is not None: err = pd.to_numeric(df[ce], errors="coerce").to_numpy()
            else: book.note(f"{p.get('_fig', '')} {p.get('letter', '')}: error column {b['error']} not found (bars drawn without)")
        ax.bar(xo, v, width=w * 0.94, color=b.get("color", "#595959"), edgecolor="black", linewidth=0.5, hatch=b.get("hatch") or None, zorder=3,
               yerr=err, error_kw={"elinewidth": 0.6, "capsize": 2, "capthick": 0.6, "zorder": 4} if err is not None else None)
        if p.get("zero_labels", True):
            for xi, vi in zip(xo, v):
                if vi == 0: ax.text(xi, 0, "0", ha="center", va="bottom", fontsize=st["tick_label"] - 1.5, zorder=6)
        drawn.append({"label": b.get("label") or str(c), "color": b.get("color", "#595959"), "kind": "bar", "hatch": b.get("hatch")})
    pt = p.get("points")
    if pt:
        c = book.col(df, pt.get("column", -1), p["sheet"]); v = pd.to_numeric(df[c], errors="coerce")
        ax.plot(xs, v, linestyle="none", marker=pt.get("marker", "D"), ms=pt.get("ms", 5.5), mfc=pt.get("color", "#000000"), mec="white", mew=0.9, zorder=8)
        drawn.append({"label": pt.get("label") or str(c), "color": pt.get("color", "#000000"), "kind": "markers", "marker": pt.get("marker", "D"), "filled": True, "ms": pt.get("ms", 5.5), "mec": "white"})
    cats = p.get("categories") or [str(v) for v in df[book.col(df, p.get("category", 0), p["sheet"])]]
    ax.set_xticks(xs); ax.set_xticklabels(cats[:n]); ax.set_xlim(-0.6, n - 0.4)
    _apply_axes(ax, st, {k_: p.get(k_) for k_ in ("xtitle", "ytitle")}); ax.tick_params(axis="x", length=0)
    fs_ = st["tick_label"]
    for _ in range(10):                                    # category names never run into each other: smaller text when needed
        fig.canvas.draw(); r_ = fig.canvas.get_renderer(); bb = [t.get_window_extent(r_) for t in ax.get_xticklabels() if t.get_text()]
        gap_ = 0.5 * fs_ * fig.dpi / 72.0                      # at least half a letter between two names
        if all(bb[i].x1 + gap_ <= bb[i + 1].x0 for i in range(len(bb) - 1)) or fs_ <= 5: break
        fs_ -= 0.5; ax.tick_params(axis="x", labelsize=fs_)
    if p.get("ylim"): ax.set_ylim(*p["ylim"])
    _letter(ax, p, st)

X_TAIL = re.compile(r"[\s_]+(2\s*θ|2\s*theta|two\s*theta|tth\b|position|pos\b).*$|(2\s*θ|2\s*theta)\s*\(.*$", re.I)
ROW_TAIL = re.compile(r"^(.*?)[\s_]*row\s*$", re.I)

def tick_pairs(df):
    """The pairs of a tick sheet: [(code, x column, row column)]. A row column "<code> row" is paired only with the
    position column whose header, without its 2θ / unit tail, is exactly <code> (so "B" never takes "B' 2θ (°)", and
    "C" never takes "Cal 2θ (°)"). Returns also the row columns that have no exact partner."""
    cols = [str(c) for c in df.columns]; out, lonely = [], []
    for c in cols:
        m = ROW_TAIL.match(c)
        if not m: continue
        code = m.group(1).strip()
        xc = next((d for d in cols if d != c and not ROW_TAIL.match(d) and X_TAIL.search(d) and X_TAIL.sub("", d).strip() == code), None)
        (out.append((code, xc, c)) if xc else lonely.append(c))
    return out, lonely

def tick_rows(df):
    """[(code, x array)] from a tick sheet in either layout: pairs ("<code> 2θ (°)", "<code> row"), or a long table with a
    phase / code column and a position column (one reflection per row)."""
    import pandas as pd
    pairs, _ = tick_pairs(df)
    if pairs:
        return [(code, pd.to_numeric(df[xc], errors="coerce").dropna().to_numpy(), float(pd.to_numeric(df[rc], errors="coerce").dropna().iloc[0]) if pd.to_numeric(df[rc], errors="coerce").notna().any() else None) for code, xc, rc in pairs]
    cols = [str(c) for c in df.columns]
    cc = next((c for c in cols if norm(c) in ("phase", "labelcode", "code", "phasecode", "label") or "labelcode" in norm(c)), None)
    xc = next((c for c in cols if "theta" in norm(c) or norm(c) in ("2th", "tth", "position")), None)
    if cc and xc:
        out = []
        for k, g in df.groupby(cc, sort=False):
            v = pd.to_numeric(g[xc], errors="coerce").dropna().to_numpy()
            if len(v): out.append((str(k), v, None))
        return out
    return []

def _ticks(ax, book, sheet, recipe, st, size=None):
    """Bragg tick rows from a tick sheet (pairs "<phase> 2θ (°)" + "<phase> row", or a long reflection list)."""
    df = book.sheet(sheet)
    _, lonely = tick_pairs(df)
    for c in lonely: book.note(f"sheet '{sheet}': column '{c}' has no partner '<phase> 2θ (°)' with exactly that phase name (row not drawn)")
    found = tick_rows(df)
    if not found: raise Missing(f"sheet '{sheet}' has no pairs of columns '<phase> 2θ (°)' and '<phase> row', and no phase + 2θ columns")
    rows = []
    for k, (name, x, y0) in enumerate(found):
        rows.append((name, x, y0, phase_of(name, recipe.get("phases")) or {}))
    order = recipe.get("tick_order")                     # optional: the codes from top to bottom
    if order: rows.sort(key=lambda r: order.index(r[0]) if r[0] in order else len(order))
    elif all(r[2] is not None for r in rows): rows.sort(key=lambda r: -r[2])         # the file's own row numbers: highest on top
    al = next((i for i, r in enumerate(rows) if str(r[3].get("name", "")).lower().startswith("alite")), None)
    if not order and al is not None and al > (len(rows) - 1) / 2: rows.reverse()      # as before 5.55: alite is the top row
    n = len(rows); pos, labs, cols = [], [], []
    for i, (name, x, _, ph) in enumerate(rows):                                      # evenly spaced rows, first one on top
        y = n - 1 - i; col = ph.get("color") or recipe.get("_auto_colors", {}).get(name) or "#000000"
        ax.plot(x, [y] * len(x), linestyle="none", marker="|", ms=6.0 if n <= 7 else max(3.0, 42.0 / n), mew=0.7, color=col, zorder=3)
        pos.append(y); labs.append(ph.get("letter") or name); cols.append(col)
    ax.set_ylim(-0.7, n - 0.3)
    fs = size or max(4.5, min(st["tick_label"] - 1.5, 44.0 / max(n, 1)))                 # many phases: smaller letters, never overlapping
    ax.set_yticks(pos); ax.set_yticklabels(labs, fontsize=fs, fontweight="bold")
    for t, col in zip(ax.get_yticklabels(), cols): t.set_color(col)
    ax.tick_params(axis="y", length=0)
    return n

OBS_LW = 0.8              # the observed curve of a fit (0.6 before 5.59.11: too thin to see well)
DIFF_COLOUR = "#000000"   # the difference curve: black (it was grey, #555555, hard to see) - it has a row of its own
OBS_STYLE = "line"        # how the observed curve of a fit is drawn unless the recipe or you say otherwise: "line" or "dots"
CALC_DASH = (0, (4.0, 1.6))  # the calculated curve over an observed LINE is dashed: two lines of different kinds, both seen where they lie on each other


def _block_rietveld(fig, cell, book, p, recipe, st, drawn):
    """One sample: fit (observed as a plain line with the calculated curve dashed over it, or as dots with obs_style='dots'),
    difference (off with show_diff=False),
    Bragg tick rows, and the zoomed inset in the fit row. Every setting here can be given per panel (the recipe), or
    changed for one panel only from the graph itself (right click on that panel)."""
    import numpy as np
    nt = 0
    try: nt = len(tick_rows(book.sheet(p["ticks"]))) if p.get("ticks") else 0
    except Exception: nt = 0
    has_t = bool(p.get("ticks")) and p.get("show_ticks", True); show_diff = p.get("show_diff", True)
    if show_diff:
        hr = p.get("heights") or ([3.0, 0.85, max(0.6, 0.95 * max(nt, 7) / 7)] if has_t else [3.0, 0.85])     # the tick block grows with the number of phases
    else:
        hr = [3.0, max(0.6, 0.95 * max(nt, 7) / 7)] if has_t else [1.0]
    gs = cell.subgridspec(len(hr), 1, height_ratios=hr, hspace=p.get("gap", 0.0))
    a1 = fig.add_subplot(gs[0])
    a2 = fig.add_subplot(gs[1], sharex=a1) if show_diff else None
    a3 = fig.add_subplot(gs[2 if show_diff else 1], sharex=a1) if has_t else (a2 or a1)
    tag = f"{p.get('_fig', '')} {p.get('letter', '')}"
    _r, _c = p.get("cell", [0, 0]); pkey = p.get("letter") or f"{_r},{_c}"           # which panel this is (right click anywhere in it)
    for a in {a1, a2, a3} - {None}: _apply_axes(a, st); a._pf_panel_key = pkey
    curves = []
    dots = p.get("obs_style", OBS_STYLE) != "line"
    calc_ls = p.get("calc_style") or ("-" if dots else CALC_DASH)
    try:
        x, yo, _ = book.xy(p["profile"], p.get("x", "2theta_deg"), p.get("obs", "Yobs_counts"))
        if dots: a1.plot(x, yo, linestyle="none", marker="o", ms=p.get("obs_ms", 1.6), mfc="none", mec="#000000", mew=0.35, zorder=3)
        else: a1.plot(x, yo, linestyle="-", lw=p.get("obs_lw", OBS_LW), color="#000000", zorder=3)
        curves.append((x, yo))
        xc, yc, _ = book.xy(p["profile"], p.get("x", "2theta_deg"), p.get("calc", "Ycalc_counts")); a1.plot(xc, yc, color="#CC0000", lw=0.9 if dots else 1.0, linestyle=calc_ls, zorder=4)
        xl = p.get("xlim") or [float(np.nanmin(x)), float(np.nanmax(x))]
        m = (x >= xl[0]) & (x <= xl[1]); a1.set_ylim(0, p.get("ymax_factor", 1.8) * float(np.nanmax(yo[m] if m.any() else yo)))
        if not any(d["label"] == "Observed" for d in drawn):
            drawn.append({"label": "Observed", "color": "#000000", "kind": "markers" if dots else "line", "marker": "o", "filled": False, "ms": 3, "lw": 0.9, "ls": "-"})
            drawn.append({"label": "Calculated", "color": "#CC0000", "kind": "line", "lw": 0.9, "ls": "-" if dots else "--"})
    except Missing as e: book.note(f"{tag}: fit not drawn, {e}")
    if show_diff:
        try:
            xd, yd, _ = book.xy(p["profile"], p.get("x", "2theta_deg"), p.get("diff", "Ydiff_counts")); a2.axhline(0, color="#000000", lw=0.4, zorder=1); a2.plot(xd, yd, color=DIFF_COLOUR, lw=0.7, zorder=3)
            if not any(d["label"] == "Difference" for d in drawn): drawn.append({"label": "Difference", "color": DIFF_COLOUR, "kind": "line", "lw": 0.8, "ls": "-"})
        except Missing as e: book.note(f"{tag}: difference not drawn, {e}")
    if has_t:
        try: _ticks(a3, book, p["ticks"], recipe, st, p.get("tick_letter_size"))
        except Missing as e: book.note(f"{tag}: tick rows not drawn, {e}")
    xl = p.get("xlim") or ([float(np.nanmin(x)), float(np.nanmax(x))] if curves else [10, 70])
    a1.set_xlim(*xl)
    if p.get("shade"): a1.axvspan(p["shade"][0], p["shade"][1], color="#000000", alpha=0.13, lw=0, zorder=0)
    from matplotlib.ticker import MaxNLocator
    a1.tick_params(labelbottom=False)
    if a2 is not None:
        a2.tick_params(axis="y", labelsize=st["tick_label"] - 1.5)
        if has_t: a2.tick_params(labelbottom=False)
        a2.yaxis.set_major_locator(MaxNLocator(nbins=2, prune="both", symmetric=True))       # the numbers of two rows never run into each other
    a1.yaxis.set_major_locator(MaxNLocator(nbins=6, prune="lower" if p.get("gap", 0.0) < 0.03 else None))
    if p.get("ytitle") is not None: a1.set_ylabel(p["ytitle"], fontsize=st["axis_title"])
    if a2 is not None and p.get("diff_title", "Diff.") and p.get("ytitle") is not None: a2.set_ylabel(p.get("diff_title", "Diff."), fontsize=st["tick_label"])
    if p.get("xtitle") is not None: a3.set_xlabel(p["xtitle"], fontsize=st["axis_title"])
    else: a3.tick_params(labelbottom=bool(p.get("xnumbers", True)))
    ttl = str(p.get("title") or "")
    if p.get("rwp") is not None:
        try: ttl += ("\n" if p.get("rwp_newline") else (", " if ttl else "")) + r"$\mathregular{R_{wp}}$ = " + f"{float(p['rwp']):.2f} %"
        except (TypeError, ValueError): book.note(f"{tag}: Rwp '{p['rwp']}' is not a number (left out)")
    if ttl: a1.set_title(((str(p.get("letter")) + " ") if p.get("letter") else "") + ttl, fontsize=st["axis_title"], loc="left", fontweight="bold", pad=3, linespacing=1.15)
    ins = cap = None
    if p.get("zoom"):
        r = p.get("inset", [0.60, 0.50, 0.38, 0.46]); ins = a1.inset_axes(r); _apply_axes(ins, st); ins.tick_params(labelsize=st["tick_label"] - 1.5, length=2); zs = p["zoom"]; zr = p.get("zoom_xlim", [31, 35])
        try:
            zx, zo, _ = book.xy(zs, p.get("zoom_x", 0), p.get("zoom_obs") or {"contains": "observed"}); ins.plot(zx, zo, linestyle="none" if dots else "-", marker="o" if dots else None, lw=p.get("obs_lw", OBS_LW), ms=1.8, mfc="none", mec="#000000", mew=0.35, color="#000000", zorder=3)
            zx2, zc, _ = book.xy(zs, p.get("zoom_x", 0), p.get("zoom_calc") or {"contains": "calculated"}); ins.plot(zx2, zc, color="#CC0000", lw=0.9 if dots else 1.0, linestyle=calc_ls, zorder=4)
            try:
                zx3, zd, _ = book.xy(zs, p.get("zoom_x", 0), p.get("zoom_diff") or {"contains": "difference"})
                if p.get("zoom_diff_lift"):                # a true difference (around zero) is shown under the curves of the zoom, as a lifted difference column would be
                    zx3 = np.asarray(zx3, float); zd = np.asarray(zd, float); zo_ = np.asarray(zo, float); zx_ = np.asarray(zx, float)
                    mz = (zx_ >= zr[0]) & (zx_ <= zr[1]); md = (zx3 >= zr[0]) & (zx3 <= zr[1])
                    if mz.any() and md.any():
                        base = float(np.nanmin(zo_[mz])); top_ = float(np.nanmax(zo_[mz])); zd = zd + (base - float(np.nanmax(zd[md])) - 0.06 * (top_ - base))
                ins.plot(zx3, zd, color=DIFF_COLOUR, lw=0.6, zorder=2)
            except Missing as e: book.note(f"{tag}: inset without difference, {e}")
        except Missing as e: book.note(f"{tag}: inset not drawn, {e}")
        ins.set_xlim(*zr)
        if p.get("zoom_auto"): book.note(f"{tag}: zoomed part {zr[0]:g}-{zr[1]:g}° chosen by the app, where most labelled peaks lie (the workbook gives no zoom range for it)")
        try:
            vis = [l_.get_ydata()[(np.asarray(l_.get_xdata(), float) >= zr[0]) & (np.asarray(l_.get_xdata(), float) <= zr[1])] for l_ in ins.get_lines()]
            vis = np.concatenate([np.asarray(v_, float) for v_ in vis if len(v_)]); lo_, hi_ = float(np.nanmin(vis)), float(np.nanmax(vis))
            if p.get("inset_headroom"): ins.set_ylim(lo_ - 0.05 * (hi_ - lo_), hi_ + float(p["inset_headroom"]) * (hi_ - lo_))     # room for the caption above the highest point
        except Exception: pass
        ins.set_yticklabels([]); ins.tick_params(axis="y", labelleft=False)
        cap = ins.text(0.5, 0.97, p.get("zoom_text", "Zoom of shaded region"), transform=ins.transAxes, ha="center", va="top", fontsize=st["tick_label"] - 2)
    lspec = (p.get("labels") or (label_spec(p, recipe) if p.get("show_labels") is True else None)) if p.get("show_labels", True) else None
    if lspec:                                     # the panel's own labels; or, switched on for a panel planned without them, those of its sample in the workbook's label sheet
        try: _labels(a1, book, dict(lspec, _ylim_fixed=bool(p.get("ylim"))), curves, st, fig)
        except Missing as e: book.note(f"{tag}: labels not drawn, {e}")
        if p.get("zoom") and ins is not None and p.get("zoom_labels", True):
            _zoom_labels(ins, book, lspec, st, fig, cap, tag)
    if p.get("legend_in_panel"):
        h = _handles([d for d in drawn if d["label"] in ("Observed", "Calculated")]); a1.legend(handles=h, loc="upper left", fontsize=st["legend"], frameon=False, handlelength=1.6, borderaxespad=0.6)
    return a1

def _handles(items):
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    out = []
    for d in items:
        k = d.get("kind", "line")
        if k in ("bar", "square"): out.append(Patch(facecolor=d["color"], edgecolor="black" if k == "bar" else d["color"], linewidth=0.5 if k == "bar" else 0, hatch=d.get("hatch") or None, label=d["label"]))
        elif k == "markers": out.append(Line2D([], [], linestyle="none", marker=d.get("marker", "o"), ms=max(3.5, d.get("ms", 4)), mfc=d["color"] if d.get("filled", True) else "none", mec=d.get("mec", d["color"]), mew=0.7, label=d["label"]))
        elif k == "line+markers": out.append(Line2D([], [], color=d["color"], lw=d.get("lw", 1), linestyle=d.get("ls", "-"), marker=d.get("marker", "o"), ms=4, mfc=d["color"] if d.get("filled", True) else "white", mec=d["color"], label=d["label"]))
        else: out.append(Line2D([], [], color=d["color"], lw=d.get("lw", 1), linestyle=d.get("ls", "-"), label=d["label"]))
    return out

def _legend_items(book, leg, recipe, drawn):
    """The entries of a legend: listed ones (colour from the phase table or from a label sheet), or everything that was drawn."""
    items = leg.get("items")
    if not items:
        seen, out = set(), []
        for d in drawn:
            if d["label"] not in seen: seen.add(d["label"]); out.append(d)
        return out
    colmap = {}
    if leg.get("colors_from_labels"):
        for sh in ([leg["colors_from_labels"]] if isinstance(leg["colors_from_labels"], str) else leg["colors_from_labels"]):
            try:
                df = book.sheet(sh); cl = book.col(df, "Label", sh); cc = book.col(df, {"contains": "colour"}, sh, optional=True) or book.col(df, {"contains": "color"}, sh)
                for _, r in df.iterrows():
                    for part in re.split(r"[+/,\s()\[\]]+", str(r[cl])):
                        if part and part not in colmap and str(r[cc]).startswith("#"): colmap[part] = str(r[cc]).strip()
            except Missing as e: book.note(f"legend colours: {e}")
    out = []
    for it in items:
        if "code" in it:
            ph = next((p for p in recipe.get("phases") or [] if p.get("letter") == it["code"]), None); col = it.get("color") or colmap.get(it["code"]) or (ph or {}).get("color")
            if not col: col = "#000000"; book.note(f"legend: no colour found for '{it['code']}' (black used)")
            out.append({"label": f"{it['code']} {it.get('text', '')}".strip(), "color": col, "kind": "square"})
        else: out.append(next((d for d in drawn if d["label"] == it.get("label")), {"label": it.get("label", ""), "color": it.get("color", "#000000"), "kind": it.get("kind", "line"), "hatch": it.get("hatch"), "ls": it.get("ls", "-"), "marker": it.get("marker", "o"), "filled": it.get("filled", True), "lw": it.get("lw", 1)}))
    return out


# ---------------------------------------------------------------------------------------------- one figure
def draw_figure(f, book, recipe):
    """Draw one figure of a recipe. Returns the matplotlib Figure."""
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    st = _style(recipe); st.update(f.get("style") or {})
    with matplotlib.rc_context({"font.family": "sans-serif", "font.sans-serif": [st["font"], "Arial", "Liberation Sans", "DejaVu Sans"], "pdf.fonttype": 42, "svg.fonttype": "none", "hatch.linewidth": 0.5, "axes.unicode_minus": True, "mathtext.default": "regular"}):
        W = f.get("width_mm", 175) * MM; H = f.get("height_mm", 120) * MM
        fig = Figure(figsize=(W, H), facecolor="white"); FigureCanvasAgg(fig)
        lay = f.get("layout") or {}; rows = lay.get("rows", [1]); cols = lay.get("cols", [1]); leg = f.get("legend") or {}; below = leg.get("where", "below") == "below" and bool(leg)
        nlines = (leg.get("rows", 1) if below else 0) + (1.2 if f.get("note") else 0)
        bottom = (lay.get("bottom_mm", 11) + 4.6 * nlines) * MM / H
        gs = fig.add_gridspec(len(rows), len(cols), height_ratios=rows, width_ratios=cols, left=lay.get("left_mm", 15) * MM / W, right=1 - lay.get("right_mm", 4) * MM / W, top=1 - lay.get("top_mm", 6) * MM / H, bottom=bottom,
                              hspace=lay.get("hspace", 0.0 if lay.get("sharex") else 0.34), wspace=lay.get("wspace", 0.22))
        drawn = []; first = None; legend_cell = None
        for p in f.get("panels") or []:
            p = dict(p); p["_fig"] = f.get("name", ""); r, c = p.get("cell", [0, 0]); kind = p.get("type", "xy")
            key = p.get("letter") or f"{r},{c}"                 # identifies this panel for a change made to it alone (right click on the panel)
            try:
                if kind == "legend": legend_cell = (gs[r, c], p); continue
                if kind == "rietveld":
                    _block_rietveld(fig, gs[r, c], book, p, recipe, st, drawn); continue       # tags its own axes (a1/a2/a3) with the panel key
                ax = fig.add_subplot(gs[r, c], sharex=first if (lay.get("sharex") and first is not None) else None); first = first or ax
                (_panel_bars if kind == "bars" else _panel_twin if kind == "twin" else _panel_xy)(fig, ax, book, p, recipe, st, drawn)
                ax._pf_panel_key = key
                if not hasattr(fig, "_pf_cells"): fig._pf_cells = []
                fig._pf_cells.append((ax, (r, c)))
                if lay.get("sharex") and r < len(rows) - 1: ax.tick_params(labelbottom=False); ax.set_xlabel("")
            except Missing as e: book.note(f"{f.get('name', '')} {p.get('letter', '')}: not drawn, {e}")
        if lay.get("sharey"):                              # panels of one row share one y range (e.g. a stack and its zoom)
            by_row = {}
            for ax_, rc_ in getattr(fig, "_pf_cells", []): by_row.setdefault(rc_[0] if lay["sharey"] != "all" else 0, []).append(ax_)
            for axs_ in by_row.values():
                if len(axs_) > 1:
                    lo_ = min(min(a_.get_ylim()) for a_ in axs_); hi_ = max(max(a_.get_ylim()) for a_ in axs_)
                    for a_ in axs_: a_.set_ylim(lo_, hi_)
        if legend_cell:
            cell, p = legend_cell; ax = fig.add_subplot(cell); ax.axis("off"); it = _legend_items(book, p.get("legend") or leg, recipe, drawn)
            fs = st["legend"]; lg = nt_ = None
            for _ in range(8):                             # the legend and the note stay inside the figure: smaller text when needed
                for a_ in (lg, nt_):
                    if a_ is not None: a_.remove()
                lg = ax.legend(handles=_handles(it), loc="upper left", fontsize=fs, frameon=False, handlelength=2.6, borderaxespad=0.2, labelspacing=0.55) if it else None
                nt_ = ax.text(0.02, 0.02, p["note"], transform=ax.transAxes, ha="left", va="bottom", fontsize=fs - 0.5, color="#000000", linespacing=1.3) if p.get("note") else None
                fig.canvas.draw(); r_ = fig.canvas.get_renderer(); fw = fig.bbox.width
                if all(a_.get_window_extent(r_).x1 <= fw - 2 for a_ in (lg, nt_) if a_ is not None) or fs <= 5: break
                fs -= 0.5
            if fs < st["legend"]: book.note(f"{f.get('name', '')}: legend text set to {fs:g} pt to fit its cell")
        elif below:
            it = _legend_items(book, leg, recipe, drawn)
            if it:
                ncol = leg.get("ncol") or math.ceil(len(it) / max(1, leg.get("rows", 1)))
                fig.legend(handles=_handles(it), loc="lower center", bbox_to_anchor=(0.5, (1.6 + (5.2 if f.get("note") else 0)) * MM / H), ncol=ncol, fontsize=st["legend"], frameon=False, handlelength=1.1 if all(d.get("kind") == "square" for d in it) else 2.2, handleheight=0.9, columnspacing=1.0, handletextpad=0.4, borderaxespad=0)
        if f.get("note"): fig.text(0.5, 1.6 * MM / H, f["note"], ha="center", va="bottom", fontsize=st["legend"] - 0.5, color="#000000")
        if f.get("ytitle"): fig.text(2.2 * MM / W, (bottom + 1 - lay.get("top_mm", 6) * MM / H) / 2, f["ytitle"], rotation=90, ha="left", va="center", fontsize=st["axis_title"])
        if f.get("xtitle"): fig.text(0.5, bottom - 8.2 * MM / H, f["xtitle"], ha="center", va="top", fontsize=st["axis_title"])
        _fit_inside(fig, gs, f, book)
        fig._pf_rc = {"font.family": "sans-serif", "font.sans-serif": [st["font"], "Arial", "Liberation Sans", "DejaVu Sans"], "pdf.fonttype": 42, "hatch.linewidth": 0.5}; fig._pf_dpi = st["dpi"]
        fig.canvas.draw()
    return fig

def _fit_inside(fig, gs, f, book):
    """Nothing may stick out of the page: titles over the top row, tick numbers at the right, long y titles at the left.
    The panel grid is moved in until the drawn content fits (the figure size stays as the recipe says)."""
    fig.canvas.draw(); r = fig.canvas.get_renderer(); W, H = fig.bbox.width, fig.bbox.height; pad = 3.0
    changed = False
    for _ in range(4):
        bb = [a.get_tightbbox(r) for a in fig.axes if a.get_visible() and a.axison]
        bb = [b for b in bb if b is not None]
        if not bb: return
        top = max(b.y1 for b in bb); right = max(b.x1 for b in bb); left = min(b.x0 for b in bb)
        kw = {}
        if top > H - pad: kw["top"] = gs.top - (top - H + pad) / H
        if right > W - pad: kw["right"] = gs.right - (right - W + pad) / W
        if left < pad: kw["left"] = gs.left + (pad - left) / W
        if not kw: break
        gs.update(**kw); changed = True
        for a in fig.axes:                                 # axes of nested grids (Rietveld blocks) are not moved by update(): place them again
            ss = a.get_subplotspec() if hasattr(a, "get_subplotspec") else None
            if ss is not None: a.set_position(ss.get_position(fig))
        fig.canvas.draw()
    if changed: book.note(f"{f.get('name', '')}: the panels were moved in a little so that titles and numbers stay inside the page")

CONFIRMED_ACTIONS = []          # the assistant actions the user confirmed in this session; written into the provenance of the figures that follow

def _sha256(path):
    import hashlib
    try:
        with open(path, "rb") as f: return hashlib.sha256(f.read()).hexdigest()
    except Exception: return None

def write_provenance(base, facts, app_version=""):
    """<base>_provenance.json next to a figure: when, which version, which input files (SHA-256), which settings. Never a key, never data rows."""
    import datetime
    d = {"written": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "app": "Origin Plot Studio", "app_version": app_version}
    d.update(facts); p = base + "_provenance.json"
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, indent=1, ensure_ascii=False, default=str)
    return p

FIG_SIZE = (11.7, 6.5)          # landscape, the size of the preview figure
FIG_FONT = ["Arial", "Liberation Sans", "DejaVu Sans"]
FIG_PT = {"axis_title": 13, "tick_label": 11, "label": 10}

def _figure():
    import matplotlib
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    rc = {"font.family": "sans-serif", "font.sans-serif": FIG_FONT, "pdf.fonttype": 42, "axes.unicode_minus": True, "mathtext.default": "regular", "hatch.linewidth": 0.5}
    return matplotlib, Figure, FigureCanvasAgg, rc

def _plain_axes(ax, lw=0.9):
    for s_ in ax.spines.values(): s_.set_linewidth(lw)
    ax.tick_params(direction="in", width=lw, length=4, labelsize=FIG_PT["tick_label"]); ax.grid(False); ax.set_facecolor("white")

def _save_figure(fig, rc, base, dpi=300):
    import matplotlib
    out = []
    with matplotlib.rc_context(rc):
        for ext in ("png", "pdf"): fig.savefig(f"{base}.{ext}", dpi=dpi if ext == "png" else None, facecolor="white"); out.append(f"{base}.{ext}")
    return out

def stacked_figure(traces, base, offset_mode="auto_percent", offset_value=None, palette=None, shared_peak_guides=(), xtitle="2\u03b8 (\u00b0)", ytitle="Intensity (offset)", xlim=None, facts=None, app_version=""):
    """Several patterns stacked with a vertical offset, in one landscape figure. Writes PNG, PDF and the provenance file. Returns the files."""
    matplotlib, Figure, Canvas, rc = _figure()
    with matplotlib.rc_context(rc):
        fig = Figure(figsize=FIG_SIZE, facecolor="white"); Canvas(fig); ax = fig.add_axes([0.07, 0.13, 0.76, 0.82]); _plain_axes(ax)
        step = draw_stacked(ax, traces, offset_mode, offset_value, palette, shared_peak_guides, xlim, FIG_PT["label"], 0.9)
        ax.spines["right"].set_visible(False); ax.spines["top"].set_visible(False); ax.set_xlabel(xtitle, fontsize=FIG_PT["axis_title"]); ax.set_ylabel(ytitle, fontsize=FIG_PT["axis_title"])
    files = _save_figure(fig, rc, base)
    d = {"what": "stacked patterns (waterfall)", "layout_mode": "stacked_offset", "offset_mode": offset_mode, "offset_value": offset_value, "offset_step_used": step, "palette": list(palette or OKABE_ITO), "shared_peak_guides": [list(g) if isinstance(g, (list, tuple)) else g for g in shared_peak_guides or ()],
         "traces": [t[0] for t in traces], "confirmed_assistant_actions": list(CONFIRMED_ACTIONS)}; d.update(facts or {})
    return files + [write_provenance(base, d, app_version)]

def read_phase_amounts(path):
    """Phase amounts as in phase_amounts_template.csv: columns Sample, Phase, Code, wt%. Returns [{"sample", "phase", "code", "wt"}]."""
    import csv
    rows = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f); cols = {norm(c): c for c in rd.fieldnames or []}
        need = [k for k in ("sample", "phase") if k not in cols] + ([] if any(k in cols for k in ("wt", "wtpct", "wtpercent", "amount")) else ["wt%"])
        if need: raise Missing(f"the phase-amounts file needs the columns Sample, Phase, Code, wt% (missing: {', '.join(need)})")
        wc = next(cols[k] for k in ("wt", "wtpct", "wtpercent", "amount") if k in cols)
        for r in rd:
            try: w = float(str(r[wc]).replace(",", "."))
            except (TypeError, ValueError): continue
            if str(r[cols["sample"]]).strip(): rows.append({"sample": str(r[cols["sample"]]).strip(), "phase": str(r[cols["phase"]]).strip(), "code": str(r.get(cols.get("code", ""), "") or "").strip(), "wt": w})
    if not rows: raise Missing("the phase-amounts file holds no rows with a sample and a number")
    return rows

def rietveld_two_panel(x, yobs, ycalc, ticks, amounts, base, title=None, phases=None, samples=None, facts=None, app_version=""):
    """Panel A: observed (circles), calculated (line) and their difference drawn below them with an offset, with tick rows of the phases.
    Panel B: stacked bars of the phase amounts (rows of read_phase_amounts) for the samples. One landscape figure; names stand at the bars, not in a box."""
    import numpy as np
    matplotlib, Figure, Canvas, rc = _figure(); x, yobs, ycalc = np.asarray(x, float), np.asarray(yobs, float), np.asarray(ycalc, float)
    if not (x.size == yobs.size == ycalc.size and x.size > 2): raise Missing("observed and calculated patterns need the same number of points")
    table = phases or []; pal = ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9", "#8C564B", "#7F7F7F", "#A6761D", "#9467BD", "#000000"]
    def colour(name, k): return (phase_of(name, table) or {}).get("color") or pal[k % len(pal)]
    with matplotlib.rc_context(rc):
        fig = Figure(figsize=FIG_SIZE, facecolor="white"); Canvas(fig); gs = fig.add_gridspec(1, 2, width_ratios=[2.3, 1], left=0.075, right=0.90, top=0.92, bottom=0.20, wspace=0.26)
        a = fig.add_subplot(gs[0]); b = fig.add_subplot(gs[1]); _plain_axes(a); _plain_axes(b)
        top = float(np.nanmax(yobs)); diff = yobs - ycalc; dspan = float(np.nanmax(diff) - np.nanmin(diff)) or 1.0; names = list(ticks or {}); row_h = 0.045 * top
        d0 = -0.06 * top - float(np.nanmax(diff)); tick0 = d0 + float(np.nanmin(diff)) - 0.05 * top               # the difference sits under the pattern, the tick rows under the difference
        a.plot(x, yobs, ls="none", marker="o", ms=2.2, mfc="none", mec="#000000", mew=0.4, zorder=3); a.plot(x, ycalc, color="#CC0000", lw=1.0, zorder=4); a.plot(x, diff + d0, color=DIFF_COLOUR, lw=0.7, zorder=2)
        a.axhline(d0, color="#BBBBBB", lw=0.4, zorder=1)
        for k, nm in enumerate(names):
            y_ = tick0 - k * row_h; pos = np.asarray(ticks[nm], float); col = colour(nm, k)
            a.plot(pos, np.full(pos.size, y_), ls="none", marker="|", ms=7, mew=0.8, color=col, zorder=3)
            a.annotate((phase_of(nm, table) or {}).get("letter") or nm, xy=(1.0, y_), xycoords=("axes fraction", "data"), xytext=(4, 0), textcoords="offset points", ha="left", va="center", fontsize=FIG_PT["label"] - 1, color=col, fontweight="bold", annotation_clip=False)
        a.set_xlim(float(x.min()), float(x.max())); a.set_ylim(tick0 - (len(names) + 0.3) * row_h, top * 1.10); a.set_xlabel("2\u03b8 (\u00b0)", fontsize=FIG_PT["axis_title"]); a.set_ylabel("Intensity (counts)", fontsize=FIG_PT["axis_title"])
        ip = int(np.argmax(yobs)); a.annotate("Observed", xy=(x[ip], yobs[ip]), xytext=(14, -2), textcoords="offset points", fontsize=FIG_PT["label"], color="#000000", va="top")
        a.annotate("Calculated", xy=(x[ip], yobs[ip]), xytext=(14, -16), textcoords="offset points", fontsize=FIG_PT["label"], color="#CC0000", va="top")
        a.annotate("Difference", xy=(float(x.min()), d0), xytext=(6, 5), textcoords="offset points", fontsize=FIG_PT["label"], color=DIFF_COLOUR, va="bottom")
        a.set_title(("(a) " + title) if title else "(a)", loc="left", fontsize=FIG_PT["axis_title"], fontweight="bold", pad=6)
        order = samples or list(dict.fromkeys(r["sample"] for r in amounts)); kinds = list(dict.fromkeys((r["code"] or r["phase"]) for r in amounts if r["sample"] in order)); bottoms = np.zeros(len(order)); ends = []
        for k, ph in enumerate(kinds):
            v = np.array([sum(r["wt"] for r in amounts if r["sample"] == s_ and (r["code"] or r["phase"]) == ph) for s_ in order]); col = colour(next((r["phase"] for r in amounts if (r["code"] or r["phase"]) == ph), ph), k)
            b.bar(np.arange(len(order)), v, bottom=bottoms, width=0.62, color=col, edgecolor="white", linewidth=0.6, zorder=3)
            for i, (vi, bi) in enumerate(zip(v, bottoms)):
                if vi >= 5: b.text(i, bi + vi / 2, f"{vi:.0f}", ha="center", va="center", fontsize=FIG_PT["label"] - 1, color="white", zorder=5)
            if v[-1] > 0: ends.append((bottoms[-1] + v[-1] / 2, ph, col))
            bottoms = bottoms + v
        gap = 4.0; last = None                                  # names at the last bar, pushed apart so they never overlap
        for yy, ph, col in sorted(ends):
            yy2 = yy if last is None or yy - last >= gap else last + gap; last = yy2
            b.annotate(ph, xy=(len(order) - 1 + 0.31, yy), xytext=(6, 0), textcoords="offset points", ha="left", va="center", fontsize=FIG_PT["label"] - 1, color=col, fontweight="bold", annotation_clip=False) if yy2 == yy else b.annotate(ph, xy=(len(order) - 1 + 0.31, yy), xytext=(6, (yy2 - yy) * 4), textcoords="offset points", ha="left", va="center", fontsize=FIG_PT["label"] - 1, color=col, fontweight="bold", annotation_clip=False)
        b.set_xticks(np.arange(len(order))); b.set_xticklabels(order, rotation=30 if max(len(s_) for s_ in order) > 6 else 0, ha="right" if max(len(s_) for s_ in order) > 6 else "center"); b.set_xlim(-0.6, len(order) - 0.4); b.set_ylim(0, max(100.0, float(bottoms.max()) * 1.02))
        b.set_ylabel("Phase content (wt.%)", fontsize=FIG_PT["axis_title"]); b.spines["top"].set_visible(False); b.spines["right"].set_visible(False); b.tick_params(axis="x", length=0); b.set_title("(b) Phase amounts", loc="left", fontsize=FIG_PT["axis_title"], fontweight="bold", pad=6)
    files = _save_figure(fig, rc, base)
    d = {"what": "Rietveld fit with phase amounts (two panels)", "phases_ticked": names, "phase_library_entries": [{"letter": p_.get("letter"), "name": p_.get("name")} for p_ in table], "samples": order, "phase_amounts": amounts, "confirmed_assistant_actions": list(CONFIRMED_ACTIONS)}; d.update(facts or {})
    return files + [write_provenance(base, d, app_version)]

def save_spec_figure(spec, base, facts=None, app_version="", curve_w=1.5, axis_w=1.5):
    """A figure spec of the app (for example a TGA graph: TG on the left axis, DTG on the right) as a landscape PNG and PDF with its provenance file."""
    import smart_plots as sp
    matplotlib, Figure, Canvas, rc = _figure()
    with matplotlib.rc_context(rc):
        fig = Figure(figsize=FIG_SIZE, dpi=100, facecolor="white"); Canvas(fig); sp.preview_figure(spec, fig, curve_w, axis_w, keep_aspect=False)
    files = _save_figure(fig, rc, base); d = {"confirmed_assistant_actions": list(CONFIRMED_ACTIONS)}; d.update(facts or {})
    return files + [write_provenance(base, d, app_version)]

def run(workbook, recipe, outdir, only=None, log=None, stop=None, formats=("pdf", "png"), app_version="", origin=None):
    """Draw the figures of a recipe from a workbook into outdir. Returns {"files": [...], "notes": [...], "figures": [...], "text": summary}.
    origin: make_driver(folder) of the app (real Origin or its dry run): each figure is also built in Origin as <figure>.opju
    (in outdir/origin), with its data in worksheets; what Origin cannot build is listed in "origin" of the result."""
    import matplotlib
    say = log or (lambda m: None); book = Book(load_sheets(workbook)); os.makedirs(outdir, exist_ok=True); files, done, failed, origin_done = [], [], [], []
    want = [norm(o) for o in (only or [])]
    for f in recipe.get("figures") or []:
        nm = f.get("name", "Figure"); fn = f.get("file") or re.sub(r"[^A-Za-z0-9_-]+", "_", nm)
        if want and not any(w and (w == norm(nm) or w in norm(nm) or w in norm(fn)) for w in want): continue
        if stop and stop(): break
        try:
            fig = draw_figure(f, book, recipe)
            with matplotlib.rc_context(fig._pf_rc):
                for ext in formats:
                    p = os.path.join(outdir, fn + "." + ext); fig.savefig(p, dpi=fig._pf_dpi if ext != "pdf" else None, facecolor="white"); files.append(p)
            try: write_provenance(os.path.join(outdir, fn), {"what": "composed paper figure", "figure": nm, "recipe": recipe.get("title", ""), "recipe_configuration": f, "inputs": [{"file": os.path.basename(workbook), "sha256": _sha256(workbook)}],
                                                            "phase_library_entries": [{"letter": ph.get("letter"), "name": ph.get("name"), "color": ph.get("color")} for ph in recipe.get("phases") or []],
                                                            "label_sheets": sorted({(q.get("labels") or {}).get("sheet") for q in f.get("panels") or [] if (q.get("labels") or {}).get("sheet")}), "notes": list(book.notes), "confirmed_assistant_actions": list(CONFIRMED_ACTIONS)}, app_version)
            except Exception: pass
            done.append(nm); say(f"{nm}: saved as {fn}.pdf and {fn}.png (600 dpi)")
            if origin is not None:
                try:
                    from opstudio import origin as O_
                    r_ = O_.draw_in_origin(origin, fig, fn[:48], "figure", os.path.join(outdir, "origin"),
                                           keep_open=True, export_dpi=fig._pf_dpi, width_mm=f.get("width_mm", 175))
                    origin_done.append({"figure": nm, "project": r_["project"], "differences": r_["differences"]})
                    say(f"{nm}: built in Origin as {os.path.basename(r_['project'])}" + (f" ({len(r_['differences'])} difference(s) listed)" if r_["differences"] else ""))
                except Exception as e:
                    book.note(f"{nm}: not built in Origin ({type(e).__name__}: {str(e)[:120]})")
        except Exception as e:
            failed.append(nm); book.note(f"{nm}: NOT drawn ({type(e).__name__}: {e})"); say(f"!! {nm} could not be drawn: {type(e).__name__}: {e}")
    text = f"{len(done)} figure(s) drawn" + (f", {len(failed)} not drawn ({', '.join(failed)})" if failed else "") + (f"; {len(book.notes)} note(s)" if book.notes else "")
    try:
        with open(os.path.join(outdir, "figures_report.txt"), "w", encoding="utf-8") as fh:
            fh.write(f"Workbook: {workbook}\nRecipe: {recipe.get('title', '')}\n{text}\nNo number of the workbook was changed and no sheet was sorted: the sheets are only read.\n\n" + ("Notes (what was missing or moved):\n" + "\n".join("- " + n for n in book.notes) if book.notes else "Everything the recipe asks for was found."))
    except Exception: pass
    return {"files": files, "notes": list(book.notes), "figures": done, "failed": failed, "text": text, "folder": outdir, "origin": origin_done}

SPEC_DOC = ('A figure = {"name","file","width_mm","height_mm","layout":{"rows":[ratios],"cols":[ratios],"sharex":bool},"panels":[...],"legend":{"where":"below","rows":1,"items":[{"label":..}]},"note":".."}. '
            'Panel "type":"xy": {"cell":[row,col],"letter":"(a)","title","xtitle","ytitle","xlim","ylim","xticks","xreverse","yfrom0","series":[{"sheet","x":column,"y":column|[columns]|"others","kind":"line|markers|line+markers","color":"#hex","lw","ls":"-|--|:","marker":"o|s|^|D","filled":bool,"label","optional":bool}]}. '
            'Panel "type":"bars" (grouped bars, one group per row of the sheet): {"cell","sheet","categories":[names],"bars":[{"column","color","hatch":"/|\\\\|x","label"}],"points":{"column","label"},"xtitle","ytitle","ylim"}. '
            'A column is its exact name, {"contains":"text"} or a position (0 = first, -1 = last).')


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3: print("use: python paper_figures.py <workbook.xlsx> <recipe name or .json> [output folder] [FigA FigB ...]"); sys.exit(1)
    res = run(sys.argv[1], load_recipe(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "Paper_figures"), only=sys.argv[4:] or None, log=print)
    print(res["text"]); print("\n".join("- " + n for n in res["notes"]))
