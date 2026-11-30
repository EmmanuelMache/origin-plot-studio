"""The formatting ribbon of Workspace, laid out as in Word: a quick-access bar (Save, Undo, Redo), the tabs Home, Insert, Draw,
Design, Layout, Axes, Lines (File is the one File menu of the top bar), and in each tab groups of large and small buttons with the group's name underneath. ⌃ folds the ribbon to
its tabs (or hides it; Ctrl+F1), ⚙ chooses which groups are shown.

Everything works on the graph on show (Workspace) - or click on a text, a curve or the axes in the graph, double click a title to type
it, right click for more. Text: font, size, A↑ A↓, bold, italic, colour, X² superscript and X₂ subscript (written ^{...} and _{...},
shown as real superscript and subscript here, in the publication files and in Origin). Design: ready-made looks, as Word's Styles.
Every change is kept with the graph (and in a saved session) and can be undone (Ctrl+Z) and redone (Ctrl+Y).
No number of your data is changed by any of this."""
import copy
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFontDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QScrollArea, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget)
import smart_plots as sp

ROLE_TEXT = {"title": "Graph title", "axis_titles": "Axis titles", "numbers": "Axis numbers", "labels": "Peak labels and other text", "legend": "Legend"}
SIZES = ["6", "7", "8", "9", "10", "11", "12", "14", "16", "18", "20", "24", "28", "32", "36"]
ROLES_ALL = list(ROLE_TEXT)
LOOKS = [   # Design > Looks, as Word's Styles: (name, what it does, the format)
    ("App look", "How the app draws it", None),
    ("Black & white", "Black text, axes and curves", {"text": {r: {"colour": "#000000"} for r in ROLES_ALL}, "axis": {"colour": "#000000"}, "lines": {"*": {"colour": "#000000"}}}),
    ("Bold paper", "Bold letters, heavier axes and curves", {"text": {r: {"bold": True} for r in ROLES_ALL}, "axis": {"width": 2.0}, "lines": {"*": {"width": 2.0}}}),
    ("Light", "Normal letters, fine axes and curves", {"text": {r: {"bold": False} for r in ROLES_ALL}, "axis": {"width": 0.8}, "lines": {"*": {"width": 1.0}}}),
    ("Slides", "Large letters for a presentation", {"text": {"title": {"size": 18, "bold": True}, "axis_titles": {"size": 16, "bold": True}, "numbers": {"size": 14}, "labels": {"size": 13}, "legend": {"size": 13}}, "axis": {"width": 2.0}, "lines": {"*": {"width": 2.5}}}),
    ("Serif", "Times New Roman everywhere", {"text": {r: {"family": "Times New Roman"} for r in ROLES_ALL}}),
    ("Navy", "Dark blue axes and titles", {"text": {"title": {"colour": "#00205b"}, "axis_titles": {"colour": "#00205b"}, "numbers": {"colour": "#00205b"}}, "axis": {"colour": "#00205b"}}),
]
_ICONS = {}


def icon(glyph, colour="#18222F", size=32):
    """A button picture drawn from a symbol (no picture files to install)."""
    key = (glyph, colour, size)
    if key not in _ICONS:
        pm = QPixmap(size, size); pm.fill(Qt.transparent)
        p = QPainter(pm); f = QFont("Segoe UI Symbol"); f.setPixelSize(int(size * 0.78)); p.setFont(f); p.setPen(QColor(colour))
        p.drawText(pm.rect(), Qt.AlignCenter, glyph); p.end()
        _ICONS[key] = QIcon(pm)
    return _ICONS[key]


def _big(glyph, text, tip, fn, checkable=False):
    """A large button: the picture over its name (as Paste in Word)."""
    b = QToolButton(); b.setText(text); b.setToolTip(tip); b.setIcon(icon(glyph)); b.setIconSize(QSize(30, 30)); b.setCheckable(checkable)
    b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon); b.setAutoRaise(True); b.setMinimumWidth(58); b.setObjectName("big")
    b.clicked.connect(lambda *_: fn())
    return b


def _small(glyph, text, tip, fn, checkable=False, colour="#18222F"):
    """A small button: the picture beside its name (as Cut, Copy in Word)."""
    b = QToolButton(); b.setText(text); b.setToolTip(tip); b.setIcon(icon(glyph, colour, size=18)); b.setIconSize(QSize(16, 16)); b.setCheckable(checkable)
    b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon if text else Qt.ToolButtonIconOnly); b.setAutoRaise(True)
    b.clicked.connect(lambda *_: fn())
    return b


def _btn(text, tip, fn, checkable=False, width=None):
    b = QToolButton(); b.setText(text); b.setToolTip(tip); b.setCheckable(checkable); b.setAutoRaise(True)
    if width: b.setFixedWidth(width); b.setObjectName("mini")
    b.clicked.connect(lambda *_: fn())
    return b


def _col(*widgets):
    """Small buttons one above the other."""
    w = QWidget(); v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(1)
    for x in widgets:
        v.addWidget(x)
    v.addStretch(1)
    return w


def _row(*widgets):
    w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(2)
    for x in widgets:
        h.addWidget(x)
    h.addStretch(1)
    return w


def _group(title, *widgets, launcher=None):
    """A group of the ribbon: its controls, its name underneath and - where there is more - ↘ for the full dialog (as in Word)."""
    f = QFrame(objectName="ribgroup")
    v = QVBoxLayout(f); v.setContentsMargins(6, 2, 4, 0); v.setSpacing(1)
    h = QHBoxLayout(); h.setSpacing(3)
    for w_ in widgets:
        h.addWidget(w_)
    v.addLayout(h, 1)
    foot = QHBoxLayout(); foot.setContentsMargins(0, 0, 0, 0)
    lab = QLabel(title, objectName="ribname"); lab.setAlignment(Qt.AlignCenter)
    foot.addWidget(lab, 1)
    if launcher:
        l_ = QToolButton(); l_.setText("↘"); l_.setAutoRaise(True); l_.setToolTip(f"More: {title}"); l_.setObjectName("launch"); l_.clicked.connect(lambda *_: launcher())
        foot.addWidget(l_)
    v.addLayout(foot)
    f.title = title
    return f


ALL_PANELS = "All panels"          # the Panel row of a workbook figure: the entry that changes every panel at once

class Ribbon(QWidget):
    """The ribbon: its tabs (self.head) sit in the top bar of the window, beside the buttons there; the buttons of the chosen tab below."""
    MODES = ["Always show the ribbon", "Show tabs only", "Hide the ribbon (Ctrl+F1 shows it)"]

    def __init__(self, w):
        super().__init__()
        self.w = w; self.setObjectName("ribbon")
        self.bar = QTabBar(objectName="ribtabs"); self.bar.setDrawBase(False); self.bar.setExpanding(False)
        self.stack = QStackedWidget(objectName="ribbody")
        lay_ = QVBoxLayout(self); lay_.setContentsMargins(6, 0, 6, 4); lay_.addWidget(self.stack)
        self.bar.currentChanged.connect(self.stack.setCurrentIndex)
        self.tabBarClicked = self.bar.tabBarClicked; self.tabBarDoubleClicked = self.bar.tabBarDoubleClicked
        self.undo_st, self.redo_st = {}, {}
        self.groups = {}                       # "Tab / Group" -> frame (Customise the ribbon)
        # ------------------------------------------------------------ the controls (kept by name: the rest of the app uses them)
        self.role = QComboBox(); self.role.addItems(list(ROLE_TEXT.values())); self.role.setToolTip("What to change - or click on it in the graph")
        self.role.currentIndexChanged.connect(lambda *_: self.show_state())
        self.edit = QLineEdit(); self.edit.setMinimumWidth(230); self.edit.setPlaceholderText("Type the title (X² superscript, X₂ subscript), Enter")
        self.edit.returnPressed.connect(self.apply_text)
        self.which = QComboBox(); self.which.addItems(["x axis", "y axis"]); self.which.setToolTip("Which axis title you type")
        self.which.currentIndexChanged.connect(lambda *_: self.show_state())
        self.family = QComboBox(); self.family.setEditable(True); self.family.addItems([""] + sp.FONT_FAMILIES); self.family.setToolTip("Font"); self.family.setMinimumWidth(140)
        self.family.lineEdit().setPlaceholderText("Font")
        self.family.activated.connect(lambda *_: self.style_text(family=self.family.currentText().strip() or None))
        self.size = QComboBox(); self.size.setEditable(True); self.size.addItems([""] + SIZES); self.size.setToolTip("Font size (pt)"); self.size.setFixedWidth(56)
        self.size.activated.connect(lambda *_: self._size())
        self.size.lineEdit().returnPressed.connect(self._size)
        self.bold = _btn("B", "Bold (Ctrl+B)", lambda: self.style_text(bold=self.bold.isChecked()), True, 26)
        self.italic = _btn("I", "Italic (Ctrl+Shift+I)", lambda: self.style_text(italic=self.italic.isChecked()), True, 26)
        f_ = self.bold.font(); f_.setBold(True); self.bold.setFont(f_); f_ = self.italic.font(); f_.setItalic(True); self.italic.setFont(f_)
        self.sup = _btn("x²", "Superscript: the selected letters (Ctrl+Shift++)", lambda: self.wrap("^"), width=28)
        self.sub = _btn("x₂", "Subscript: the selected letters (Ctrl+=)", lambda: self.wrap("_"), width=28)
        self.tcol = _btn("A", "Text colour", lambda: self.pick_colour("text"), width=28); self.tcol.setStyleSheet("border-bottom: 3px solid #C00000; font-weight: 600;")
        grow = _btn("A↑", "Bigger letters", lambda: self.step_size(+1), width=30); shrink = _btn("A↓", "Smaller letters", lambda: self.step_size(-1), width=30)
        clear = _small("⌫", "", "Clear the format of this text", self.clear_text)
        self.kind = QComboBox(); self.kind.addItems([k for k in sp.KINDS if not k.startswith("Gallery")]); self.kind.setToolTip("Change the kind of graph (how the file is read)")
        self.kind.activated.connect(lambda *_: self.change_kind())
        self.legend = QComboBox(); self.legend.addItems(["Legend: automatic", "Legend: on", "Legend: off"])
        self.legend.activated.connect(lambda *_: self.set_fmt(legend={0: None, 1: "on", 2: "off"}[self.legend.currentIndex()]))
        self.title_on = QComboBox(); self.title_on.addItems(["Title: automatic", "Title: hidden"])
        self.title_on.activated.connect(lambda *_: self.set_fmt(hide_title=bool(self.title_on.currentIndex()) or None))
        self.orient = QComboBox(); self.orient.addItems(sp.ORIENTATIONS); self.orient.setToolTip("Landscape or portrait page")
        self.orient.activated.connect(lambda *_: (w.orient.setCurrentText(self.orient.currentText()), w.look_changed()) if hasattr(w, "orient") else None)
        self.x0, self.x1, self.y0, self.y1 = (QLineEdit() for _ in range(4))
        for e_, t_ in ((self.x0, "x from"), (self.x1, "x to"), (self.y0, "y from"), (self.y1, "y to")):
            e_.setPlaceholderText(t_); e_.setFixedWidth(66); e_.returnPressed.connect(self.apply_ranges)
        self.axw = QDoubleSpinBox(); self.axw.setRange(0, 6); self.axw.setSingleStep(0.25); self.axw.setSpecialValueText("auto"); self.axw.setSuffix(" pt")
        self.axw.setToolTip("Axis line weight"); self.axw.editingFinished.connect(lambda: self.set_axis(width=self.axw.value() or None))
        self.curve = QComboBox(); self.curve.setMinimumWidth(170); self.curve.setToolTip("Which curve - or all")
        self.curve.currentIndexChanged.connect(lambda *_: self.show_state())
        self.lw = QDoubleSpinBox(); self.lw.setRange(0, 10); self.lw.setSingleStep(0.25); self.lw.setSpecialValueText("auto"); self.lw.setSuffix(" pt")
        self.lw.setToolTip("Line weight"); self.lw.editingFinished.connect(lambda: self.set_line(width=self.lw.value() or None))
        mode = lambda i: (lambda: w.modes.button(i).click())
        # ------------------------------------------------------------ the tabs
        self._add("Home", [
            _group("Clipboard", _big("⧉", "Copy", "Copy the picture of the graph (Ctrl+Shift+C)", lambda: w.copy_view()), _col(_small("🖼", "Save picture", "Save the picture", lambda: w.save_view()),
                   _small("⟲", "Reset look", "Back to how the app draws this graph", self.reset))),
            _group("Font", _col(_row(self.family, self.size, grow, shrink), _row(self.bold, self.italic, self.sub, self.sup, self.tcol, clear)), launcher=self.font_dialog),
            _group("Text (or click it in the graph)", _col(_row(self.role, self.which), _row(self.edit, _btn("Apply", "Apply the typed title", self.apply_text)))),
            _group("Editing", _col(_small("↶", "Undo", "Undo the last change of this graph's look (Ctrl+Z)", self.undo), _small("↷", "Redo", "Redo (Ctrl+Y)", self.redo),
                   _small("✎", "Edit on the graph", "Click a text, a curve or the axes in the graph; double click a title to type it; right click for more", lambda: self._say("Click a text, a curve or the axes in the graph; double click a title to type it; right click for more."))))
        ])
        self._add("Insert", [
            _group("Design", _big("✏", "Sketch a design", "Draw how the figure should look (frames, the zoom, curves, titles, legend) - or trace a photo of a sketch - and the app lays your graphs out that way", self.sketch)),
            _group("Graphs", _big("➕", "Add files", "Add data files (Ctrl+O)", lambda: w.add_files()), _big("▦", "Panel figure", "A figure for a paper: the ticked graphs as (a), (b) …", lambda: w.make_board() if hasattr(w, "make_board") else None)),
        ])
        self._add("Draw", [
            _group("Draw", _big("✍", "Draw freely", "Draw your design with a pen, your finger (touch screen) or the mouse", lambda: self.sketch_pen())),
            _group("Mouse on the graph", _big("🔍", "Zoom", "Drag a box to zoom (Z)", mode(0)), _big("✋", "Pan", "Drag to move (P)", mode(1)), _big("↔", "Select range", "Drag a 2θ / x range (S)", mode(2)), _big("▭", "Zoom area", "Choose or move the shaded zoomed part: drag across the graph, or drag the grey band (A)", mode(3)),
                   _big("⤢", "Reset axes", "The whole graph again (double click on it, Ctrl+R)", lambda: w.reset_axes())),
        ])
        self.gallery = QWidget(); gl = QHBoxLayout(self.gallery); gl.setContentsMargins(0, 0, 0, 0); gl.setSpacing(3)
        for name, tip, fmt in LOOKS:
            b = QToolButton(); b.setText(name.replace("&", "&&")); b.setToolTip(tip); b.setObjectName("look"); b.setFixedSize(92, 52)
            if fmt:
                st = (fmt.get("text") or {}).get("axis_titles") or (fmt.get("text") or {}).get("title") or {}
                ff = b.font(); ff.setBold(bool(st.get("bold"))); ff.setPointSizeF(9.5 if st.get("size", 0) < 15 else 11.5)
                if st.get("family"): ff.setFamily(st["family"])
                b.setFont(ff)
                if st.get("colour") and st["colour"] != "#000000": b.setStyleSheet(f"color: {st['colour']};")
            b.clicked.connect(lambda *_, f=fmt, n=name: self.apply_look(f, n))
            gl.addWidget(b)
        self._add("Design", [
            _group("Looks", self.gallery),
            _group("Page and parts", _col(self.orient, self.title_on, self.legend)),
        ])
        self._add("Layout", [
            _group("Put the ticked graphs together", _big("☰", "Stack", "One above the other with an offset", lambda: w.tools.group("stack")), _big("≋", "Overlay", "On common axes", lambda: w.tools.group("overlay")),
                   _big("▤", "Panels", "One panel each", lambda: w.tools.group("panels")), _big("✨", "Decide for me", "XRD fits and patterns: the app decides", lambda: w.tools.xrd_auto()),
                   _big("▦", "Panel figure", "A figure for a paper: the ticked graphs as (a), (b) …", lambda: w.make_board() if hasattr(w, "make_board") else None)),
            _group("Graph type", _col(self.kind)),
        ])
        self._add("Axes", [
            _group("Range (Enter applies)", _col(_row(self.x0, self.x1), _row(self.y0, self.y1)), _col(_btn("Apply", "Use these ranges", self.apply_ranges), _btn("Automatic", "The app's ranges again", self.auto_ranges))),
            _group("Axes", _big("▭", "Axis colour", "Colour of the axes, ticks included", lambda: self.pick_colour("axis")), _col(QLabel("Weight"), self.axw)),
        ])
        self._add("Lines", [
            _group("Curves", _col(self.curve, _row(QLabel("Weight"), self.lw)), _big("╱", "Line colour", "Colour of this curve (or of all)", lambda: self.pick_colour("line")),
                   _big("⟲", "Automatic", "The app's colours and weights again", lambda: self.set_fmt(lines=None))),
        ])
        # ------------------------------------------------------------ quick access (left) and the ribbon's own buttons (right)
        qa = QWidget(); qh = QHBoxLayout(qa); qh.setContentsMargins(4, 0, 8, 0); qh.setSpacing(0); self.quick_bar = qa
        for g_, tip, fn in (("💾", "Save the session (Ctrl+S)", lambda: w.save_session()), ("↶", "Undo (Ctrl+Z)", self.undo), ("↷", "Redo (Ctrl+Y)", self.redo)):
            qh.addWidget(_small(g_, "", tip, fn))

        rc = QWidget(); rh = QHBoxLayout(rc); rh.setContentsMargins(0, 0, 4, 0); rh.setSpacing(0)
        self.fold = _small("⌃", "", "Show tabs only / the whole ribbon (Ctrl+F1 hides it)", self.toggle_fold)
        opts = QToolButton(); opts.setText("⚙"); opts.setAutoRaise(True); opts.setToolTip("Ribbon display options and Customise the ribbon"); opts.setPopupMode(QToolButton.InstantPopup)
        om = QMenu(opts)
        for i, t in enumerate(self.MODES):
            om.addAction(t, lambda i=i: self.set_display(i))
        om.addSeparator(); om.addAction("Customise the ribbon…", self.customise)
        opts.setMenu(om)
        rh.addWidget(self.fold); rh.addWidget(opts)
        self.head = QWidget(objectName="ribhead"); hh = QHBoxLayout(self.head); hh.setContentsMargins(6, 0, 6, 0); hh.setSpacing(4)
        hh.addWidget(qa); hh.addWidget(self.bar); hh.addStretch(1); hh.addWidget(rc)
        self.tabBarDoubleClicked.connect(lambda *_: self.toggle_fold())
        self.tabBarClicked.connect(lambda *_: self.set_display(0) if self.display == 1 else None)
        self.setCurrentIndex(0)
        try:
            import workspace_qt as WQ
            cfg = WQ.load_cfg()
        except Exception:
            cfg = {}
        self.hidden = set(cfg.get("ribbon_hidden") or [])
        self.apply_hidden()
        self.display = 0
        mode0 = cfg.get("ribbon_mode")
        if mode0 is None:                                              # a small screen: the ribbon starts folded to its tabs (a click opens it)
            try:
                from PySide6.QtWidgets import QApplication
                mode0 = 1 if QApplication.primaryScreen().availableGeometry().height() < 900 else 0
            except Exception:
                mode0 = 0
        self.set_display(int(mode0), save=False)
        for key, fn in (("Ctrl+Z", self.undo), ("Ctrl+Y", self.redo), ("Ctrl+B", lambda: (self.bold.toggle(), self.style_text(bold=self.bold.isChecked()))),
                        ("Ctrl+Shift+I", lambda: (self.italic.toggle(), self.style_text(italic=self.italic.isChecked()))), ("Ctrl+=", lambda: self.wrap("_")),
                        ("Ctrl+Shift++", lambda: self.wrap("^")), ("Ctrl+F1", lambda: self.set_display(0 if self.display == 2 else 2))):
            sc = QShortcut(QKeySequence(key), w); sc.setContext(Qt.WindowShortcut); sc.activated.connect(fn)

    # ------------------------------------------------------------------ the ribbon itself: tabs, folding, customising
    def _add(self, name, groups):
        w = QWidget(); h = QHBoxLayout(w); h.setContentsMargins(4, 3, 4, 1); h.setSpacing(2)
        for i, g in enumerate(groups):
            if i:
                ln = QFrame(); ln.setFrameShape(QFrame.VLine); ln.setObjectName("ribsep"); h.addWidget(ln); g.sep = ln
            h.addWidget(g); self.groups[f"{name} / {g.title}"] = g
        h.addStretch(1)
        self.addTab(w, name)

    # a tab widget's calls, kept
    def addTab(self, w, name):
        self.stack.addWidget(w); return self.bar.addTab(name)

    def count(self):
        return self.bar.count()

    def tabText(self, i):
        return self.bar.tabText(i)

    def currentIndex(self):
        return self.bar.currentIndex()

    def setCurrentIndex(self, i):
        self.bar.setCurrentIndex(i); self.stack.setCurrentIndex(i)

    def tabBar(self):
        return self.bar

    def goto(self, name):
        """Open a tab by its name."""
        for i in range(self.count()):
            if self.tabText(i) == name:
                self.setCurrentIndex(i); return i
        return -1

    def set_display(self, mode, save=True):
        """0 the whole ribbon, 1 tabs only (a click on a tab opens it), 2 hidden (Ctrl+F1, or View)."""
        self.display = mode
        full = mode == 0
        self.stack.setVisible(full)                                    # the buttons of the tab (tabs only: they fold away)
        pages = getattr(self.w, "pages", None)
        self.setVisible(mode != 2 and (pages is None or pages.currentIndex() == 0))      # Workspace only; hidden: Ctrl+F1
        self.fold.setText("⌃" if full else "⌄"); self.fold.setIcon(icon("⌃" if full else "⌄", size=18))
        if save:
            try:
                import workspace_qt as WQ
                WQ.save_cfg({"ribbon_mode": mode})
            except Exception:
                pass
            self._say(self.MODES[mode] + ".")
        return mode

    def toggle_fold(self):
        return self.set_display(1 if self.display == 0 else 0)

    def apply_hidden(self):
        for k, g in self.groups.items():
            g.setVisible(k not in self.hidden)
            if hasattr(g, "sep"):
                g.sep.setVisible(k not in self.hidden)

    def customise(self, keep=None):
        """Customise the ribbon: tick the groups you want to see (keep: a set of 'Tab / Group' names, without the dialog)."""
        if keep is None:
            d = QDialog(self.w); d.setWindowTitle("Customise the ribbon"); v = QVBoxLayout(d)
            v.addWidget(QLabel("The groups shown in the ribbon (untick what you do not need):"))
            grid = QGridLayout(); boxes = {}
            for i, k in enumerate(self.groups):
                cb = QCheckBox(k); cb.setChecked(k not in self.hidden); grid.addWidget(cb, i % 12, i // 12); boxes[k] = cb
            v.addLayout(grid)
            bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults); v.addWidget(bb)
            bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
            bb.button(QDialogButtonBox.RestoreDefaults).clicked.connect(lambda: [cb.setChecked(True) for cb in boxes.values()])
            if not d.exec():
                return None
            keep = {k for k, cb in boxes.items() if cb.isChecked()}
        self.hidden = set(self.groups) - set(keep)
        self.apply_hidden()
        try:
            import workspace_qt as WQ
            WQ.save_cfg({"ribbon_hidden": sorted(self.hidden)})
        except Exception:
            pass
        return sorted(self.hidden)

    def step_size(self, d):
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        st = (((getattr(it, "fmt", None) or {}).get("text") or {}).get(self.role_key()) or {})
        cur = st.get("size")
        if cur is None:
            ts = sp._role_texts(self.w.fig, self.role_key())
            cur = ts[0].get_fontsize() if ts else 10.0
        return self.style_text(size=max(4.0, round(float(cur) + d, 1)))

    def font_dialog(self):
        """↘ of the Font group: the whole font dialog (family, size, bold, italic) for the chosen text."""
        ts = sp._role_texts(self.w.fig, self.role_key())
        f0 = QFont(self.family.currentText() or "Arial"); f0.setPointSizeF(float(ts[0].get_fontsize()) if ts else 10.0)
        ok, f = QFontDialog.getFont(f0, self.w, "Font")
        if isinstance(ok, QFont):
            ok, f = f, ok
        if not ok:
            return "cancelled"
        return self.style_text(family=f.family(), size=round(f.pointSizeF(), 1), bold=f.bold(), italic=f.italic())

    def apply_look(self, fmt, name=""):
        """Design > Looks: a ready-made look for this graph (its texts, axes and lines); your titles and ranges stay."""
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        r = self.set_fmt(text=copy.deepcopy(fmt.get("text")) if fmt else None, axis=copy.deepcopy(fmt.get("axis")) if fmt else None,
                         lines=copy.deepcopy(fmt.get("lines")) if fmt else None)
        self._say(f"Look '{name}' for this graph. Undo: Ctrl+Z.")
        return r

    def sketch_pen(self):
        d = self.sketch()
        try:
            d.pad.tool = "pen"
        except Exception:
            pass
        return d

    # ------------------------------------------------------------------ helpers
    def item(self):
        it = self.w.current()
        return it if it is not None and getattr(it, "spec", None) is not None and not isinstance(it, sp.Board) else None

    def role_key(self):
        return list(ROLE_TEXT)[self.role.currentIndex()]

    def _say(self, t):
        self.w.set_status(t)
        return t

    def set_fmt(self, _it=None, **changes):
        """Change this graph's format; kept for undo; the graph is drawn again (rebuilt: titles and ranges are part of the drawing)."""
        it = _it or self.item()
        if it is None:
            return self._say("Show a graph in Workspace first (a panel figure takes the look of its graphs).")
        old = copy.deepcopy(getattr(it, "fmt", None) or {})
        new = copy.deepcopy(old)
        for k, v in changes.items():
            if v is None or v == {}:
                new.pop(k, None)
            else:
                new[k] = v
        if new == old:
            return "same"
        self.undo_st.setdefault(id(it), []).append(old); self.redo_st[id(it)] = []; self.last_change = __import__('time').time()
        return self._apply(it, new)

    def replace_fmt(self, it, new):
        """The whole format of a graph at once (the Edit window): one step to undo."""
        old = copy.deepcopy(getattr(it, "fmt", None) or {})
        new = {k: v for k, v in (new or {}).items() if v not in (None, {}, [], "")}
        if new == old:
            return "same"
        self.undo_st.setdefault(id(it), []).append(old); self.redo_st[id(it)] = []; self.last_change = __import__('time').time()
        return self._apply(it, new)

    def edit_dialog(self, it=None):
        """Edit this graph…: titles, fonts, axes, curves, legend, look (and the zoom / pattern-or-fit of XRD) in one window."""
        it = it or self.item()
        if hasattr(it, 'combo') and hasattr(self.w, 'workbench'):
            from workspace_graph_editor import GraphEditor
            d = GraphEditor(self.w.workbench, it); self._edit_dlg = d; d.show(); return d
        if it is None:
            return self._say("Show a graph first.")
        d = EditDialog(self, it)
        self._edit_dlg = d
        d.show()
        return d

    def _apply(self, it, fmt):
        it.fmt = fmt
        if isinstance(it, sp.Combined):                               # a combined figure is made again when the list changes: its look is kept by its graphs
            if not hasattr(self.w, "group_fmt"):
                self.w.group_fmt = {}
            self.w.group_fmt[tuple(sp.key_of(m) for m in it.members)] = fmt
        try:
            if isinstance(it, sp.Item):
                it.build(self.w.opt, it.kind)
            else:
                it.build()
        except Exception as e:
            return self._say(f"Not drawn with that change: {e}")
        self.w.draw()
        self.show_state()
        return self._say("Changed: " + it.title.strip()[:60] + ". Undo: Ctrl+Z.")

    def undo(self):
        it = self.item()
        st = self.undo_st.get(id(it)) if it is not None else None
        if not st:
            return self._say("Nothing to undo for this graph.")
        self.redo_st.setdefault(id(it), []).append(copy.deepcopy(getattr(it, "fmt", None) or {}))
        return self._apply(it, st.pop())

    def redo(self):
        it = self.item()
        st = self.redo_st.get(id(it)) if it is not None else None
        if not st:
            return self._say("Nothing to redo.")
        self.undo_st.setdefault(id(it), []).append(copy.deepcopy(getattr(it, "fmt", None) or {}))
        return self._apply(it, st.pop())

    def reset(self):
        it = self.item()
        if it is None or not getattr(it, "fmt", None):
            return self._say("This graph has the app's own look.")
        self.undo_st.setdefault(id(it), []).append(copy.deepcopy(it.fmt)); self.last_change = __import__('time').time()
        return self._apply(it, {})

    # ------------------------------------------------------------------ text
    def current_text(self):
        it = self.item()
        if it is None:
            return ""
        f = getattr(it, "fmt", None) or {}
        r = self.role_key()
        if r == "title":
            return f.get("title") if f.get("title") is not None else str(it.spec.get("title", ""))
        if r == "axis_titles":
            if self.which.currentIndex() == 0:
                return f.get("xtitle") or str(it.spec.get("xname", ""))
            named = [p for p in it.spec.get("panels", []) if str(p.get("yname", "")).strip()]
            return f.get("ytitle") or (str(named[0]["yname"]) if named else "")
        return ""

    def show_state(self):
        """The ribbon shows the format of what is chosen."""
        it = self.item()
        r = self.role_key()
        self.which.setVisible(r == "axis_titles")
        self.edit.setEnabled(r in ("title", "axis_titles"))
        self.edit.setText(self.current_text())
        st = (((getattr(it, "fmt", None) or {}).get("text") or {}).get(r) or {}) if it is not None else {}
        self.family.setCurrentText(st.get("family") or ""); self.size.setCurrentText(str(st.get("size") or "").rstrip("0").rstrip(".") if st.get("size") else "")
        self.bold.setChecked(bool(st.get("bold"))); self.italic.setChecked(bool(st.get("italic")))
        if it is not None:
            labs = ["All curves"] + list(dict.fromkeys(str(c.get("label")) for p in it.spec.get("panels", []) for c in p.get("curves", []) if not str(c.get("label", "")).startswith("_")))
            if [self.curve.itemText(i) for i in range(self.curve.count())] != labs:
                self.curve.blockSignals(True); self.curve.clear(); self.curve.addItems(labs); self.curve.blockSignals(False)
            k = self.kind.findText(it.kind)
            if k >= 0:
                self.kind.setCurrentIndex(k)
            f = getattr(it, "fmt", None) or {}
            xl, yl = f.get("xlim"), f.get("ylim")
            for e_, v in ((self.x0, xl and xl[0]), (self.x1, xl and xl[1]), (self.y0, yl and yl[0]), (self.y1, yl and yl[1])):
                e_.setText("" if v in (None, "") else f"{float(v):g}")
            self.legend.setCurrentIndex({None: 0, "on": 1, "off": 2}.get(f.get("legend"), 0))
            self.title_on.setCurrentIndex(1 if f.get("hide_title") else 0)

    def apply_text(self):
        r = self.role_key(); t = self.edit.text()
        if r == "title":
            return self.set_fmt(title=t)
        if r == "axis_titles":
            return self.set_fmt(**({"xtitle": t or None} if self.which.currentIndex() == 0 else {"ytitle": t or None}))
        return self._say("Peak labels, numbers and the legend come from your data: change their font, size and colour here.")

    def wrap(self, mark):
        """X² / X₂: the selected letters of the title box become superscript / subscript (^{..} / _{..})."""
        e = self.edit
        if not e.isEnabled():
            self.role.setCurrentIndex(1)
        s, n = e.selectionStart(), len(e.selectedText())
        t = e.text()
        if s < 0 or n == 0:
            e.insert(mark + "{}"); e.setCursorPosition(e.cursorPosition() - 1)
            return self._say("Type the superscript / subscript letters between the braces, then Enter.")
        e.setText(t[:s] + mark + "{" + t[s:s + n] + "}" + t[s + n:])
        return self.apply_text()

    def style_text(self, **kw):
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        r = self.role_key()
        txt = copy.deepcopy((getattr(it, "fmt", None) or {}).get("text") or {})
        st = dict(txt.get(r) or {})
        for k, v in kw.items():
            if v is None or v == "":
                st.pop(k, None)
            else:
                st[k] = v
        if st:
            txt[r] = st
        else:
            txt.pop(r, None)
        return self.set_fmt(text=txt or None)

    def _size(self):
        try:
            v = float(self.size.currentText().replace(",", ".")) if self.size.currentText().strip() else None
        except ValueError:
            return self._say("The size is a number of points, e.g. 10.")
        return self.style_text(size=v)

    def clear_text(self):
        return self.style_text(family=None, size=None, bold=None, italic=None, colour=None)

    # ------------------------------------------------------------------ colours, axes, lines
    def pick_colour(self, what, colour=None):
        if colour is None:
            c = QColorDialog.getColor(QColor(0, 0, 0), self, "Colour")
            if not c.isValid():
                return "cancelled"
            colour = "#%02x%02x%02x" % (c.red(), c.green(), c.blue())
        if what == "text":
            return self.style_text(colour=colour)
        if what == "axis":
            return self.set_axis(colour=colour)
        return self.set_line(colour=colour)

    def set_axis(self, **kw):
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        a = dict((getattr(it, "fmt", None) or {}).get("axis") or {})
        a.update({k: v for k, v in kw.items() if v is not None}); [a.pop(k) for k, v in kw.items() if v is None and k in a]
        return self.set_fmt(axis=a or None)

    def set_line(self, **kw):
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        key = "*" if self.curve.currentIndex() <= 0 else self.curve.currentText()
        ln = copy.deepcopy((getattr(it, "fmt", None) or {}).get("lines") or {})
        d = dict(ln.get(key) or {})
        d.update({k: v for k, v in kw.items() if v is not None}); [d.pop(k) for k, v in kw.items() if v is None and k in d]
        if d:
            ln[key] = d
        else:
            ln.pop(key, None)
        return self.set_fmt(lines=ln or None)

    def apply_ranges(self):
        def num(e):
            t = e.text().strip().replace(",", ".")
            return float(t) if t else None
        try:
            x0, x1, y0, y1 = (num(e) for e in (self.x0, self.x1, self.y0, self.y1))
        except ValueError:
            return self._say("The ranges are numbers.")
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        xs = it.spec.get("xlim") or (None, None); ys = (it.spec.get("panels") or [{}])[0].get("ylim") or (None, None)
        xl = [x0 if x0 is not None else min(xs), x1 if x1 is not None else max(xs)] if (x0 is not None or x1 is not None) and None not in xs else None
        yl = [y0 if y0 is not None else ys[0], y1 if y1 is not None else ys[1]] if (y0 is not None or y1 is not None) and None not in ys else None
        return self.set_fmt(xlim=xl, ylim=yl)

    def auto_ranges(self):
        return self.set_fmt(xlim=None, ylim=None)

    def set_zoom(self, mode=None, rng_text=None):
        """The zoomed part of this graph: 0 as in Settings, 1 on (your range or the app's), 2 off."""
        import re
        mode = 1 if mode is None else mode
        t = self.w.xrd_zoom_rng.text() if rng_text is None else rng_text
        m = re.findall(r"(?<![\d.,])-?\d+(?:[.,]\d+)?", t or "")            # '27-37' is 27 to 37, not 27 and -37
        rng = sorted(float(v.replace(",", ".")) for v in m[:2]) if len(m) >= 2 and mode == 1 else None
        it0 = self.item()
        if mode == 1 and not rng and it0 is not None and not str(it0.kind).startswith(("XRD", "Fit")):      # other graphs: the busiest part of the curve
            try:
                c = it0.spec["panels"][0]["curves"][0]; z = sp.auto_zoom(c["x"], c["y"]); rng = list(z) if z else None
            except Exception:
                rng = None
        r = self.set_fmt(zoom_off=True if mode == 2 else None, zoom_on=True if mode == 1 and not rng else None, zoom=rng)
        it = self.item()
        if mode == 1 and it is not None and not any(p.get("inset") for p in (it.spec.get("panels") or []) + [q for c in (it.spec.get("cols") or []) for q in c.get("panels", [])]):
            return self._say("No zoomed part for this graph: type a range inside its x axis (e.g. 27-37), narrower than the whole axis.")
        return r

    def change_kind(self):
        it = self.item()
        if not isinstance(it, sp.Item):
            return self._say("Show a single graph to change its kind.")
        k = self.kind.currentText()
        try:
            it.build(self.w.opt, k)
        except Exception as e:
            return self._say(f"Not drawn as {k}: {e}")
        self.w.regroup(); self.w.refresh_list()
        if it in self.w.items:
            self.w.list.setCurrentRow(self.w.items.index(it))
        return self._say(f"{it.title.strip()[:50]} drawn as {k}.")

    # ------------------------------------------------------------------ editing on the graph itself (click, double click, right click, drag)
    def hit(self, e):
        """What is under the pointer: ('text', role, artist) / ('inset', parent axes, inset axes) / ('curve', label, line) / ('axis', axes) / None."""
        fig = self.w.fig
        for r in ("title", "axis_titles", "legend", "labels", "numbers"):
            for t in sp._role_texts(fig, r):
                try:
                    if t.get_visible() and t.contains(e)[0]:
                        return ("text", r, t)
                except Exception:
                    pass
        for ax in fig.axes:
            for iax in getattr(ax, "child_axes", []):
                try:
                    if iax.get_window_extent().contains(e.x, e.y):
                        return ("inset", ax, iax)
                except Exception:
                    pass
        for ax in fig.axes:
            for ln in ax.get_lines():
                lab = str(ln.get_label())
                if lab.startswith("_") or len(ln.get_xdata()) <= 3:
                    continue
                try:
                    if ln.contains(e)[0]:
                        return ("curve", lab, ln)
                except Exception:
                    pass
        for ax in fig.axes:                                           # a figure of a workbook shown as its picture: the panel under the pointer, from where the panels lie on it
            geom = getattr(ax, "_composed_geom", None)
            if not geom:
                continue
            try:
                xd, yd = ax.transData.inverted().transform((e.x, e.y)); H, W = ax._img_shape[:2]; fx = (xd + 0.5) / W; fy = 1.0 - (yd + 0.5) / H
                for key, x0, y0, x1, y1, _xl in geom:
                    if x0 <= fx <= x1 and y0 <= fy <= y1:
                        import types as _types
                        return ("panel", _types.SimpleNamespace(_pf_panel_key=key))
            except Exception:
                pass
        for ax in fig.axes:                                           # one panel of a composed figure (Fig_C, Fig_D ...): anywhere inside it, not just its border
            if not hasattr(ax, "_pf_panel_key"):
                continue
            try:
                bb = ax.get_window_extent()
                if bb.x0 <= e.x <= bb.x1 and bb.y0 <= e.y <= bb.y1:
                    return ("panel", ax)
            except Exception:
                pass
        for ax in fig.axes:
            try:
                bb = ax.get_window_extent()
                if (bb.x0 - 6 <= e.x <= bb.x1 + 6 and bb.y0 - 6 <= e.y <= bb.y1 + 6) and not (bb.x0 + 6 < e.x < bb.x1 - 6 and bb.y0 + 6 < e.y < bb.y1 - 6):
                    return ("axis", ax)
            except Exception:
                pass
        return None

    def mark(self, artist):
        """A thin frame round what is chosen, so you see it."""
        from matplotlib.patches import Rectangle
        fig = self.w.fig
        for p_ in list(fig.patches) + list(fig.artists):
            if p_.get_gid() == "chosen":
                try:
                    p_.remove()
                except Exception:
                    pass
        try:
            r = self.w.canvas.get_renderer(); bb = artist.get_window_extent(r).transformed(fig.transFigure.inverted())
            fig.add_artist(Rectangle((bb.x0 - 0.004, bb.y0 - 0.004), bb.width + 0.008, bb.height + 0.008, transform=fig.transFigure, fill=False,
                                     ec="#2563EB", lw=1.2, ls="--", gid="chosen"))
            self.w.canvas.draw_idle()
        except Exception:
            pass

    def choose(self, h):
        """Click: the ribbon opens on what was clicked, ready to change."""
        kind = h[0]
        if kind == "text":
            r, t = h[1], h[2]
            self.role.setCurrentIndex(list(ROLE_TEXT).index(r))
            if r == "axis_titles":
                self.which.setCurrentIndex(0 if any(t is a.xaxis.label for a in self.w.fig.axes) else 1)
            self.goto("Home"); self.show_state(); self.mark(t)
            if r in ("title", "axis_titles"):
                self.edit.setFocus(); self.edit.selectAll()
            self._say(f"Chosen: {ROLE_TEXT[r].lower()}. Double click to retype it" if r in ("title", "axis_titles") else f"Chosen: {ROLE_TEXT[r].lower()}.")
            return r
        if kind == "curve":
            self.show_state(); k = self.curve.findText(h[1])
            if k >= 0:
                self.curve.setCurrentIndex(k)
            self.goto("Lines"); self.mark(h[2])
            self._say(f"Chosen: the curve '{h[1]}'. Line colour and weight in Lines, or right click.")
            return "curve"
        if kind == "axis":
            self.goto("Axes"); self.mark(h[1])
            self._say("Chosen: the axes. Range, colour and weight in Axes, or right click.")
            return "axis"
        if kind == "inset":
            self.mark(h[2]); self._say("The zoomed part: drag it to move it; right click to switch it off.")
            return "inset"
        return None

    def on_click(self, e):
        if e.button != 1 or getattr(e, "dblclick", False) or any(b.isChecked() for b in self.w.modes.buttons()):      # Zoom / Pan / Select range: they own the mouse
            return None
        h = self.hit(e)
        if h is None:
            return None
        if h[0] == "text" and h[1] == "labels":                        # a peak label or a curve's name: drag it to where you want it
            lab = self.find_label(h[2])
            if lab is not None:
                self._ldrag = dict(key=lab, art=h[2], x=e.x, y=e.y, moved=False)
                self.mark(h[2]); self._say("Drag the label to where you want it. Right click › Put the labels back undoes it.")
                return "label"
        if h[0] == "inset":                                            # start moving the zoomed part
            bb = h[1].get_window_extent(); ib = h[2].get_window_extent()
            self._drag = dict(x=e.x, y=e.y, parent=(bb.x0, bb.y0, bb.width, bb.height), rect=((ib.x0 - bb.x0) / bb.width, (ib.y0 - bb.y0) / bb.height, ib.width / bb.width, ib.height / bb.height), iax=h[2])
        return self.choose(h)

    def find_label(self, art):
        """The label of the graph that this text on the screen is: its key for 'moved by you', or None."""
        it = self.item(); ax = art.axes
        if it is None or ax is None or art.get_transform() != ax.transData:
            return None
        x, y = art.get_position()
        for pi, p_ in enumerate(sp.all_panels(it.spec)):
            y0, y1 = p_.get("ylim") or (0, 1); tol = 1e-6 * (abs(y1 - y0) or 1.0)
            for q in p_.get("placed") or []:
                if abs(q[3] - x) < 1e-9 + 1e-9 * abs(x) and abs(q[4] - y) <= tol and sp._lb(q[2]) == art.get_text():
                    return sp.label_key(pi, q)
            for q in p_.get("texts") or []:
                if abs(q[0] - x) < 1e-9 + 1e-9 * abs(x) and abs(q[1] - y) <= tol and str(q[2]) == art.get_text():
                    return f"{pi}|name|{q[2]}"
        return None

    # ---- Zoom area: choose the shaded zoomed part, or move it, with the mouse
    def zoom_area_mode(self, on):
        c = self.w.canvas
        for cid in getattr(self, "_za_cids", []):
            c.mpl_disconnect(cid)
        self._za_cids = []; self._za = None; self._za_clear()
        if on:
            self._za_cids = [c.mpl_connect("button_press_event", self._za_press), c.mpl_connect("motion_notify_event", self._za_move),
                             c.mpl_connect("button_release_event", self._za_release)]
            self._say("Zoom area: drag across a graph over the part you want shaded and zoomed; drag inside the grey band to move it, or one of its edges to make it wider or shorter. "
                      "A figure of a workbook: the panel you drag in (with 'All panels' in the Panel row: every panel).")

    def _za_where(self, e):
        """(kind, panel key, x, axes, geometry): what the mouse is over - 'composed' (a panel of a workbook figure, its
        picture) or 'graph' (a graph drawn in the window) - and the x value under it."""
        it = self.item(); ax = getattr(e, "inaxes", None)
        if it is None or ax is None or e.xdata is None:
            return None
        geom = getattr(ax, "_composed_geom", None)
        if geom is not None:
            H, W = ax._img_shape[:2]; fx = (float(e.xdata) + 0.5) / W; fy = 1.0 - (float(e.ydata) + 0.5) / H
            for key, x0, y0, x1, y1, xl in geom:
                if x0 <= fx <= x1 and y0 <= fy <= y1:
                    return ("composed", key, xl[0] + (fx - x0) / max(1e-12, x1 - x0) * (xl[1] - xl[0]), ax, (x0, y0, x1, y1, xl))
            return None
        if getattr(it, "kind", "") == sp.COMPOSED_KIND or ax not in self.w.main_axes():
            return None
        return ("graph", None, float(e.xdata), ax, None)

    def _za_current(self, w_):
        """The range of the zoomed part there now, or None."""
        it = self.item()
        if w_[0] == "composed":
            kind, now = sp.composed_zoomable(it, w_[1])
            return sp.composed_panel_value(it, w_[1], "zoom_xlim", None) if kind and now else None
        f = getattr(it, "fmt", None) or {}
        if f.get("zoom_off"): return None
        if f.get("zoom"): return list(f["zoom"])
        for p_ in (it.spec.get("panels") or []):
            if (p_.get("inset") or {}).get("xlim"): return list(p_["inset"]["xlim"])
        return None

    def _za_press(self, e):
        if getattr(e, "button", 1) != 1:
            return None
        w_ = self._za_where(e)
        if w_ is None:
            return None
        zr = self._za_current(w_); x = w_[2]
        how = self._za_how(w_, zr)
        self._za = {"where": w_, "x0": x, "x1": x, "move": how == "move", "how": how, "zr": sorted(float(v) for v in zr) if zr else None}
        self._za_show()
        return how

    def _za_span(self, w_):
        """The x range of the graph under the mouse (for how near counts as 'on the edge' and for the narrowest band)."""
        if w_[0] == "composed": return sorted(float(v) for v in w_[4][4])
        return sorted(float(v) for v in w_[3].get_xlim())

    def _za_how(self, w_, zr):
        """What a drag starting here does: 'left' / 'right' (an edge of the grey band: make it wider or shorter), 'move'
        (inside the band: move it), 'new' (elsewhere: a new band)."""
        if not zr: return "new"
        a, b = sorted(float(v) for v in zr); x = w_[2]; lo, hi = self._za_span(w_)
        tol = max(0.012 * (hi - lo), 0.06 * (b - a) if b - a < 0.2 * (hi - lo) else 0.012 * (hi - lo))      # about a few pixels; a little more on a narrow band
        tol = min(tol, 0.3 * (b - a))
        if abs(x - a) <= tol: return "left"
        if abs(x - b) <= tol: return "right"
        return "move" if a < x < b else "new"

    def _za_range(self, z=None):
        z = z if z is not None else self._za
        if z is None: return None
        how = z.get("how") or ("move" if z["move"] else "new")
        if how == "move":
            d = z["x1"] - z["x0"]; return [z["zr"][0] + d, z["zr"][1] + d]
        if how == "left": return sorted([z["x1"], z["zr"][1]])                 # the left edge dragged: wider or shorter on that side
        if how == "right": return sorted([z["zr"][0], z["x1"]])
        return sorted([z["x0"], z["x1"]])

    def _za_move(self, e):
        z = getattr(self, "_za", None)
        if not z:                                                     # not dragging: the pointer shows what a drag would do here
            w_ = self._za_where(e) if getattr(e, "inaxes", None) is not None and e.xdata is not None else None
            how = self._za_how(w_, self._za_current(w_)) if w_ is not None else None
            try: self.w.canvas.setCursor({"left": Qt.SizeHorCursor, "right": Qt.SizeHorCursor, "move": Qt.OpenHandCursor, "new": Qt.CrossCursor}.get(how, Qt.ArrowCursor))
            except Exception: pass
            return how
        if e.xdata is None or e.inaxes is not z["where"][3]:
            return None
        w_ = z["where"]
        if w_[0] == "composed":
            H, W = w_[3]._img_shape[:2]; x0, y0, x1, y1, xl = w_[4]; fx = (float(e.xdata) + 0.5) / W
            z["x1"] = xl[0] + (fx - x0) / max(1e-12, x1 - x0) * (xl[1] - xl[0])
        else:
            z["x1"] = float(e.xdata)
        self._za_show()

    def _za_clear(self):
        for a in getattr(self, "_za_art", []) or []:
            try: a.remove()
            except Exception: pass
        self._za_art = []

    def _za_show(self):
        """The band you are choosing, shown while you drag (the figure is drawn when you let go)."""
        self._za_clear(); rng = self._za_range()
        if not rng: return
        w_ = self._za["where"]; ax = w_[3]
        if w_[0] == "composed":
            from matplotlib.patches import Rectangle
            H, W = ax._img_shape[:2]; x0, y0, x1, y1, xl = w_[4]
            px = lambda v: ((v - xl[0]) / (xl[1] - xl[0]) * (x1 - x0) + x0) * W - 0.5
            a_, b_ = sorted((px(rng[0]), px(rng[1]))); top = (1 - y1) * H - 0.5; bot = (1 - y0) * H - 0.5
            r = Rectangle((a_, top), max(1.0, b_ - a_), bot - top, facecolor="#1766d8", alpha=0.18, edgecolor="#1766d8", lw=1.0, zorder=20); ax.add_patch(r); self._za_art = [r]
        else:
            self._za_art = [ax.axvspan(min(rng), max(rng), color="#1766d8", alpha=0.18, zorder=20)]
        self.w.canvas.draw_idle()

    def _za_release(self, e):
        z = getattr(self, "_za", None); self._za = None
        if not z:
            return None
        rng = self._za_range(z); self._za_clear(); w_ = z["where"]
        how = z.get("how") or ("move" if z["move"] else "new")
        if not rng or abs(z["x1"] - z["x0"]) < 1e-9 or (how in ("new", "move") and abs(rng[1] - rng[0]) < 1e-9):
            self.w.canvas.draw_idle(); return None                    # a plain click: nothing changes
        lo_, hi_ = self._za_span(w_)
        if how in ("left", "right") and rng[1] - rng[0] < 0.02 * (hi_ - lo_):      # an edge pulled over the other one: the band stays a little wide
            rng = [rng[0], rng[0] + 0.02 * (hi_ - lo_)] if how == "right" else [rng[1] - 0.02 * (hi_ - lo_), rng[1]]
        if w_[0] == "composed":
            xl = sorted(w_[4][4]); width = rng[1] - rng[0]
            if how == "new" and width < 0.02 * (xl[1] - xl[0]):
                self.w.canvas.draw_idle(); return self._say("That part is too narrow to zoom into: drag across a wider part.")
            if how == "move":                                         # moved: it stays inside the graph
                if rng[0] < xl[0]: rng = [xl[0], xl[0] + width]
                if rng[1] > xl[1]: rng = [xl[1] - width, xl[1]]
            rng = [round(float(max(xl[0], rng[0])), 2), round(float(min(xl[1], rng[1])), 2)]
            key = ALL_PANELS if self.w.panel_combo.isVisible() and self.panel_key() == ALL_PANELS else w_[1]
            r = self.set_panel_zoom(True, key, rng=rng)
            self._say(f"Zoomed part {rng[0]:g}-{rng[1]:g}" + (" in every panel" if key == ALL_PANELS else f" in panel {w_[1]}") + {"move": " (moved)", "left": " (left edge changed)", "right": " (right edge changed)"}.get(how, "") + ". Undo: Ctrl+Z.")
            return r
        r = self.set_zoom(1, f"{min(rng):.4g}-{max(rng):.4g}")
        self.xrd_bar()
        return r

    def on_motion(self, e):
        ld = getattr(self, "_ldrag", None)
        if ld and e.x is not None:
            if abs(e.x - ld["x"]) + abs(e.y - ld["y"]) < 4 and not ld["moved"]:
                return None
            a = ld["art"]; x, y = a.axes.transData.inverted().transform((e.x, e.y))
            a.set_position((x, y)); ld["moved"] = True; ld["new"] = (float(x), float(y))
            for p_ in list(self.w.fig.artists):
                if p_.get_gid() == "chosen":
                    p_.remove()
            self.w.canvas.draw_idle()
            return ld["new"]
        d = getattr(self, "_drag", None)
        if not d or e.x is None:
            return None
        px, py, pw, ph = d["parent"]; fx, fy, fw, fh = d["rect"]
        nx = min(max(fx + (e.x - d["x"]) / pw, 0.0), 1 - fw); ny = min(max(fy + (e.y - d["y"]) / ph, 0.0), 1 - fh)
        try:
            from matplotlib.transforms import Bbox
            fig = self.w.fig; inv = fig.transFigure.inverted()
            (x0, y0), (x1, y1) = inv.transform([(px + nx * pw, py + ny * ph), (px + (nx + fw) * pw, py + (ny + fh) * ph)])
            d["iax"].set_axes_locator(None); d["iax"].set_position(Bbox([[x0, y0], [x1, y1]])); self.w.canvas.draw_idle()
        except Exception:
            pass
        d["new"] = (round(nx, 3), round(ny, 3), round(fw, 3), round(fh, 3))
        return d["new"]

    def on_release(self, e):
        ld = getattr(self, "_ldrag", None); self._ldrag = None
        if ld:
            if not ld.get("moved"):
                return self.choose(("text", "labels", ld["art"]))     # a plain click: the label is chosen, as before
            it = self.item()
            mv = dict((getattr(it, "fmt", None) or {}).get("moved") or {}); mv[ld["key"]] = [ld["new"][0], ld["new"][1]]
            return self.set_fmt(moved=mv)
        d = getattr(self, "_drag", None); self._drag = None
        if not d or not d.get("new") or d["new"] == tuple(round(v, 3) for v in d["rect"]):
            return None
        return self.set_fmt(inset_rect=list(d["new"]))

    def on_double(self, e):
        """Double click on a title or an axis title: type it again (X² as ^{2}, X₂ as _{2}). True when it was a text."""
        from PySide6.QtWidgets import QInputDialog
        h = self.hit(e)
        if not h or h[0] != "text" or h[1] not in ("title", "axis_titles"):
            return False
        self.choose(h)
        t, ok = QInputDialog.getText(self.w, "Edit the text", "Text (superscript ^{...}, subscript _{...}):", text=self.edit.text())
        if ok:
            self.edit.setText(t); self.apply_text()
        return True

    def menu_items(self, m, pos):
        """Right click on the graph: what can be changed about the thing under the pointer, first."""
        c = self.w.canvas; dpr = c.devicePixelRatioF() if hasattr(c, "devicePixelRatioF") else 1.0
        ev = type("E", (), {})(); ev.x = pos.x() * dpr; ev.y = (c.height() - pos.y()) * dpr; ev.button = 3; ev.dblclick = False; ev.inaxes = None
        h = self.hit(ev); it = self.item()
        if it is None:
            return None
        ed = m.addAction("✎  Edit this graph…", lambda: self.edit_dialog(it)); f_ = ed.font(); f_.setBold(True); ed.setFont(f_)
        if not h:                                                 # on the graph but not on one part of it: the whole graph
            m.addAction("Title…", lambda: (self.role.setCurrentIndex(0), self._ask_text("title")))
            m.addAction("x axis title…", lambda: self._ask_text("x"))
            m.addAction("y axis title…", lambda: self._ask_text("y"))
            lk = m.addMenu("Look")
            for n_, tip_, f_l in LOOKS:
                lk.addAction(n_, lambda f_l=f_l, n_=n_: self.apply_look(f_l, n_))
            lg = m.addMenu("Legend")
            for t_, v_ in (("Automatic", None), ("On", "on"), ("Off", "off")):
                lg.addAction(t_, lambda v_=v_: self.set_fmt(legend=v_))
            m.addAction("Axis range…", lambda: self.edit_dialog(it).tabs.setCurrentIndex(2))
        m.addSeparator()
        if h and h[0] == "text":
            self.choose(h); r = h[1]
            if r in ("title", "axis_titles"):
                m.addAction("Edit the text… (double click)", lambda: self.on_double(ev))
            st = ((getattr(it, "fmt", None) or {}).get("text") or {}).get(r) or {}
            size0 = float(st.get("size") or h[2].get_fontsize())
            m.addAction("Bigger letters", lambda: self.style_text(size=round(size0 + 1, 1)))
            m.addAction("Smaller letters", lambda: self.style_text(size=max(4.0, round(size0 - 1, 1))))
            m.addAction("Bold on / off", lambda: self.style_text(bold=not bool(st.get("bold", h[2].get_fontweight() in ("bold", 700)))))
            m.addAction("Italic on / off", lambda: self.style_text(italic=not bool(st.get("italic"))))
            m.addAction("Colour…", lambda: self.pick_colour("text"))
            m.addAction("Back to the app's look for this text", self.clear_text)
        if (getattr(it, "fmt", None) or {}).get("moved"):
            if h and h[0] == "text" and h[1] == "labels" and self.find_label(h[2]) in it.fmt["moved"]:
                k_ = self.find_label(h[2])
                m.addAction("Put this label back", lambda: self.set_fmt(moved={a: b for a, b in it.fmt["moved"].items() if a != k_} or None))
            m.addAction("Put all moved labels back", lambda: self.set_fmt(moved=None))
        elif h and h[0] == "curve":
            self.choose(h); lab = h[1]; w0 = float(h[2].get_linewidth())
            m.addAction(f"Colour of '{lab}'…", lambda: self.pick_colour("line"))
            m.addAction("Thicker", lambda: self.set_line(width=round(w0 + 0.5, 2)))
            m.addAction("Thinner", lambda: self.set_line(width=max(0.25, round(w0 - 0.5, 2))))
        elif h and h[0] == "axis":
            m.addAction("Axis colour…", lambda: self.pick_colour("axis"))
            m.addAction("Thicker axes", lambda: self.set_axis(width=round(float(((it.fmt or {}).get("axis") or {}).get("width") or 1.5) + 0.5, 2)))
            m.addAction("Axis range… (Axes tab)", lambda: (self.goto("Axes"), self.x0.setFocus()))
        if str(getattr(it, "kind", "")).startswith(("XRD", "Fit")):
            on = self.has_zoom(it)
            m.addAction("Zoomed part: switch off" if on else "Zoomed part: switch on", lambda: self.w.xrd_zoom.setChecked(not on))
        if h and h[0] == "panel":
            self.panel_items(m, it, h[1]._pf_panel_key)
        m.addSeparator()
        m.addAction("Undo (Ctrl+Z)", self.undo); m.addAction("Redo (Ctrl+Y)", self.redo); m.addAction("Back to the app's look", self.reset)
        m.addSeparator()
        return h

    def _ask_text(self, which):
        """Title / x axis title / y axis title: typed in a small window (^{..} superscript, _{..} subscript)."""
        from PySide6.QtWidgets import QInputDialog
        it = self.item()
        if it is None:
            return None
        f = getattr(it, "fmt", None) or {}
        cur = {"title": f.get("title") if f.get("title") is not None else it.spec.get("title", ""), "x": f.get("xtitle") or it.spec.get("xname", ""),
               "y": f.get("ytitle") or next((p.get("yname") for p in it.spec.get("panels", []) if str(p.get("yname", "")).strip()), "")}[which]
        t, ok = QInputDialog.getText(self.w, "Edit the text", {"title": "Graph title", "x": "x axis title", "y": "y axis title"}[which] + " (^{..} superscript, _{..} subscript):", text=str(cur))
        if not ok:
            return None
        return self.set_fmt(**({"title": t} if which == "title" else {"xtitle": t or None} if which == "x" else {"ytitle": t or None}))

    def has_zoom(self, it):
        return any(p.get("inset") for p in (it.spec.get("panels") or []) + [q for c in (it.spec.get("cols") or []) for q in c.get("panels", [])])

    def panel_items(self, m, it, key):
        """Right click inside one panel of a figure with several (Fig_C, Fig_D ...): change that panel alone, the others stay."""
        zkind, znow = sp.composed_zoomable(it, key)
        if zkind is not None:                                         # switch it off, put it back, or add one where the figure has none
            m.addAction("Zoomed part: remove (this panel only)" if znow else ("Zoomed part: add (this panel only)" if zkind == "addable" else "Zoomed part: switch on (this panel only)"),
                        lambda: self.set_panel_zoom(not znow, key))
        import paper_figures as pf
        dots = sp.composed_panel_value(it, key, "obs_style", pf.OBS_STYLE) != "line"
        m.addAction("Observed: draw as a line, not dots (this panel only)" if dots else "Observed: draw as dots (this panel only)",
                    lambda: self.set_panel_fmt(key, obs_style="line" if dots else "dots"))
        show_diff = sp.composed_panel_value(it, key, "show_diff", True)
        m.addAction("Difference row: switch off (this panel only)" if show_diff else "Difference row: switch on (this panel only)",
                    lambda: self.set_panel_fmt(key, show_diff=False if show_diff else None))

        show_ticks = sp.composed_panel_value(it, key, 'show_ticks', True)
        m.addAction('Phase tick rows (Bragg marks): hide (this panel only)' if show_ticks else 'Phase tick rows (Bragg marks): show (this panel only)',
                    lambda: self.set_panel_fmt(key, show_ticks=False if show_ticks else None))
        can_lab, lab_on = sp.composed_panel_labels(it, key)
        if can_lab:
            m.addAction('Peak labels: hide (this panel only)' if lab_on else 'Peak labels: show (this panel only)', lambda: self.set_panel_labels(not lab_on, key))

    def set_panel_fmt(self, key, **changes):
        """One panel's own change (right click on it), kept beside the whole-graph fmt; set a field to None to go back to
        what the recipe itself says for that panel."""
        it = self.item()
        if it is None:
            return self._say("Show a graph first.")
        old = copy.deepcopy(getattr(it, "fmt", None) or {}); new = copy.deepcopy(old)
        panels = dict(new.get("panels") or {})
        per_key = changes.pop("_per_key", None)                       # {panel: {field: value}}: a change that differs from panel to panel
        if per_key is None:
            fit_keys = self.composed_panel_keys()
            per_key = {k_: dict(changes) for k_ in (fit_keys if key == ALL_PANELS else [key])}      # 'All panels': the fit settings go to every fit panel - still one step to undo
        for key, ch in per_key.items():
            cur = dict(panels.get(key) or {})
            for k, v in ch.items():
                if v is None:
                    cur.pop(k, None)
                else:
                    cur[k] = v
            if cur:
                panels[key] = cur
            else:
                panels.pop(key, None)
        if panels:
            new["panels"] = panels
        else:
            new.pop("panels", None)
        if new == old:
            return "same"
        self.undo_st.setdefault(id(it), []).append(old); self.redo_st[id(it)] = []; self.last_change = __import__('time').time()
        return self._apply(it, new)

    def xrd_bar(self):
        """Beside Zoom / Pan / Select range, for XRD graphs only: the zoomed part on or off, and the middle part of a fit."""
        it = self.item(); w = self.w
        xrd = it is not None and str(getattr(it, "kind", "")).startswith(("XRD", "Fit"))
        for wd in (w.xrd_zoom, w.xrd_zoom_rng):
            wd.setVisible(xrd)
        fit = xrd and str(it.kind).startswith("Fit")
        w.xrd_view.setVisible(fit)
        pattern = fit and sp.fit_view(it, w.opt) == sp.FIT_VIEWS[0]
        w.xrd_mid.setVisible(fit and not pattern); w.xrd_mid_lab.setVisible(fit and not pattern)
        if fit:
            w.xrd_view.blockSignals(True); w.xrd_view.setCurrentText(sp.fit_view(it, w.opt)); w.xrd_view.blockSignals(False)
        if xrd:
            w.xrd_zoom.blockSignals(True); w.xrd_zoom.setChecked(self.has_zoom(it)); w.xrd_zoom.blockSignals(False)
            f = getattr(it, "fmt", None) or {}
            w.xrd_zoom_rng.setText(f"{f['zoom'][0]:g}-{f['zoom'][1]:g}" if f.get("zoom") else "")
        if fit:
            w.xrd_mid.blockSignals(True); w.xrd_mid.setCurrentText((getattr(it, "fmt", None) or {}).get("fit_middle") or sp.FIT_MIDDLE[0]); w.xrd_mid.blockSignals(False)

    def zoom_switch(self, on):
        r = self.set_zoom(1 if on else 2, self.w.xrd_zoom_rng.text())
        self.xrd_bar()
        return r

    # ---- peak labels: every graph that has them can be drawn with or without (the preview, the files and Origin alike)
    def labels_bar(self):
        """'Peak labels' beside Zoom / Pan: shown for a graph that has labels on its peaks, bands or steps (a figure of a
        workbook has the same switch per panel, in its Panel row)."""
        w = self.w; cb = getattr(w, "peak_labels_cb", None)
        if cb is None:
            return
        it = self.item()
        own = it is not None and getattr(it, "kind", "") != sp.COMPOSED_KIND and not hasattr(it, "combo") and not (getattr(it, "spec", None) or {}).get("figtype")
        show = bool(own and sp.has_peak_labels(it))
        cb.setVisible(show)
        if show:
            cb.blockSignals(True); cb.setChecked((getattr(it, "fmt", None) or {}).get("peak_labels") is not False); cb.blockSignals(False)

    def set_peak_labels(self, on, it=None):
        """This graph with its peak labels (on) or without (off). Its curves, tick rows and data are not changed; the list of
        peaks in Results stays. A figure of a workbook: every panel that can carry labels."""
        it = it or self.item()
        if it is None:
            return self._say("Show a graph first.")
        if getattr(it, "kind", "") == sp.COMPOSED_KIND:
            return self.set_panel_labels(on, ALL_PANELS)
        r = self.set_fmt(it, peak_labels=None if on else False)
        self.labels_bar()
        return r

    def composed_label_keys(self):
        """The panels of the workbook figure on show that can carry peak labels, in order."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return []
        _p, _r, f = it.det.get("_composed", (None, None, {}))
        return [k for k in (sp.composed_panel_key(pn) for pn in f.get("panels") or []) if sp.composed_panel_labels(it, k)[0]]

    def composed_bar_keys(self):
        """The panels offered in the Panel row: the fits (their zoom, dots, difference, tick rows) and every panel with labels."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return []
        fit = set(self.composed_panel_keys()); lab = set(self.composed_label_keys()); zm = set(self.composed_zoom_keys())
        _p, _r, f = it.det.get("_composed", (None, None, {}))
        return [k for k in (sp.composed_panel_key(pn) for pn in f.get("panels") or []) if k in fit or k in lab or k in zm]

    def composed_zoom_keys(self):
        """The panels of the workbook figure on show that have a zoomed part, or can get one (a fit, a pattern)."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return []
        _p, _r, f = it.det.get("_composed", (None, None, {}))
        return [k for k in (sp.composed_panel_key(pn) for pn in f.get("panels") or []) if sp.composed_zoomable(it, k)[0]]

    def set_panel_zoom(self, on, key=None, rng=None):
        """The zoomed part of one panel (or of all panels) on or off. A panel the figure plan gives no zoom gets one: in your
        range, else where the most different phases of its labels lie (internal standards left out), else in the busiest
        part of its curve. Off: no zoom and no shaded band. One step to undo."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return self._say("Show a figure of a workbook first.")
        key = key or self.panel_key(); keys = self.composed_zoom_keys() if key == ALL_PANELS else [key]
        per, none = {}, []
        for k_ in keys:
            kind, _now = sp.composed_zoomable(it, k_)
            if kind is None: continue
            if not on: per[k_] = {"zoom": False, "zoom_add": None}; continue
            if kind == "planned":
                per[k_] = {"zoom": None, "zoom_add": None}
                if rng: per[k_]["zoom_xlim"] = list(rng)
                continue
            zr = list(rng) if rng else (sp.composed_panel_value(it, k_, "zoom_xlim", None) or sp.composed_auto_zoom(it, k_))
            if not zr: none.append(k_); continue
            per[k_] = {"zoom": None, "zoom_add": True, "zoom_xlim": [float(zr[0]), float(zr[1])]}
        if not per:
            return self._say("This panel has no curve to zoom into." if not none else "No range found for a zoomed part: type one, e.g. 31-35, and press Enter.")
        r = self.set_panel_fmt(key, _per_key=per)
        self.composed_bar()
        if none: self._say("No zoomed part added to " + ", ".join(none) + ": type a range for it.")
        return r

    def set_panel_zoom_range(self, text, key=None):
        """A range typed beside 'Zoomed part' (e.g. 27-31): the zoomed part of this panel (or all panels) shows it - added
        where there was none."""
        import re as _re
        m = _re.findall(r"(?<![\d.,])-?\d+(?:[.,]\d+)?", text or "")            # '26-31' is 26 to 31, not 26 and -31
        if len(m) < 2:
            return self._say("Type the range of the zoomed part as two numbers, e.g. 31-35.")
        a, b = sorted(float(v.replace(",", ".")) for v in m[:2])
        if not b > a:
            return self._say("The range needs two different numbers, e.g. 31-35.")
        return self.set_panel_zoom(True, key, rng=[a, b])

    def panel_key(self):
        return self.w.panel_combo.currentText()

    def set_panel_labels(self, on, key=None):
        """Peak labels of one panel of a workbook figure (or of all its panels) on or off. A fit panel planned without labels
        takes those of its sample from the workbook's label sheet; nothing is invented."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return self._say("Show a figure of a workbook first.")
        key = key or self.panel_key()
        keys = self.composed_label_keys() if key == ALL_PANELS else [key]
        _p, _r, f = it.det.get("_composed", (None, None, {})); per = {}
        for k_ in keys:
            pn = next((q for q in f.get("panels") or [] if sp.composed_panel_key(q) == k_), None)
            if pn is None or not sp.composed_panel_labels(it, k_)[0]:
                continue
            per[k_] = {"show_labels": None if bool(on) == bool(pn.get("labels")) else bool(on)}     # None: as the figure plan of the workbook says
        if not per:
            return self._say("This panel has no peak labels in the workbook (no label sheet with rows for its sample).")
        fmt0 = getattr(it, "fmt", None) or {}
        if "peak_labels" in fmt0:                                     # a whole-figure choice made earlier: the per-panel choice replaces it
            it.fmt = {k: v for k, v in fmt0.items() if k != "peak_labels"}
            for k_ in self.composed_label_keys():
                if k_ not in per:
                    pn = next((q for q in f.get("panels") or [] if sp.composed_panel_key(q) == k_), {})
                    per[k_] = {"show_labels": None if bool(fmt0["peak_labels"]) == bool(pn.get("labels")) else bool(fmt0["peak_labels"])}
        r = self.set_panel_fmt(key, _per_key=per)
        self.composed_bar()
        return r

    def composed_panel_keys(self):
        """The rietveld panels of the figure on show (Fig_C, Fig_D ...), in order - empty when it has none or just one."""
        it = self.item()
        if it is None or getattr(it, "kind", "") != sp.COMPOSED_KIND:
            return []
        _p, _r, f = it.det.get("_composed", (None, None, {}))
        return [sp.composed_panel_key(pn) for pn in f.get("panels") or [] if pn.get("type") == "rietveld"]

    def composed_bar(self):
        """A figure with several panels (Fig_C, Fig_D ...): pick one and change it alone - the zoomed part, the observed
        curve as dots or a line, the difference row - without touching the others."""
        it = self.item(); w = self.w; fit_keys = self.composed_panel_keys(); lab_keys = self.composed_label_keys(); zoom_keys = self.composed_zoom_keys()
        keys = self.composed_bar_keys() if (lab_keys or zoom_keys) else list(fit_keys)
        show = len(fit_keys) > 1 or bool(lab_keys) or bool(zoom_keys)
        fit_row = len(fit_keys) > 1 or (bool(fit_keys) and (bool(lab_keys) or bool(zoom_keys)))
        for wd in (w.panel_lab, w.panel_combo):
            wd.setVisible(show)
        for wd in (w.panel_dots, w.panel_diff, w.panel_ticks):
            wd.setVisible(show and fit_row)
        for wd in (w.panel_zoom_cb, w.panel_zoom_rng):
            wd.setVisible(show and bool(zoom_keys))
        w.panel_labels.setVisible(show and bool(lab_keys))
        if not show:
            return
        entries = keys + ([ALL_PANELS] if len(keys) > 1 else [])
        cur = w.panel_combo.currentText()
        w.panel_combo.blockSignals(True); w.panel_combo.clear(); w.panel_combo.addItems(entries)
        if cur in entries:
            w.panel_combo.setCurrentText(cur)
        w.panel_combo.blockSignals(False)
        key = w.panel_combo.currentText() or keys[0]
        every = key == ALL_PANELS
        lk = lab_keys if every else [key]
        states = [sp.composed_panel_labels(it, k_) for k_ in lk]
        can_lab = any(c_ for c_, _o in states)
        w.panel_labels.setEnabled(can_lab)
        w.panel_labels.setToolTip(("The labels on the peaks of this panel (from the label sheet of the workbook), on or off. The curves, the tick rows and the data stay as they are; the "
                                   "picture, the files and the drawing in Origin all follow this switch") if can_lab else "The workbook has no peak labels for this panel (no label sheet with rows for its sample)")
        w.panel_labels.blockSignals(True); w.panel_labels.setChecked(can_lab and all(o_ for c_, o_ in states if c_)); w.panel_labels.blockSignals(False)
        zk = zoom_keys if every else [k_ for k_ in [key] if k_ in zoom_keys]
        zs = [sp.composed_zoomable(it, k_) for k_ in zk]
        w.panel_zoom_cb.setEnabled(bool(zk)); w.panel_zoom_rng.setEnabled(bool(zk))
        w.panel_zoom_cb.setToolTip(("The zoomed part (inset) of " + ("every panel" if every else "this panel") + ": tick to show it - a panel without one gets one, where the most different "
                                    "phases of its labels lie (or in the range you type beside it) - untick to remove it and its shaded band") if zk else "This panel has no curve to zoom into")
        w.panel_zoom_cb.blockSignals(True); w.panel_zoom_cb.setChecked(bool(zs) and all(now_ for _k, now_ in zs)); w.panel_zoom_cb.blockSignals(False)
        cur_rng = sp.composed_panel_value(it, zk[0], "zoom_xlim", None) if len(zk) == 1 and zs[0][1] else None
        w.panel_zoom_rng.setText(f"{float(cur_rng[0]):g}-{float(cur_rng[1]):g}" if cur_rng else "")
        is_fit = (every and bool(fit_keys)) or key in fit_keys
        for wd in (w.panel_dots, w.panel_diff, w.panel_ticks):
            wd.setEnabled(is_fit)
        if not is_fit:                                                # a panel that is not a fit (a pattern, a stack): its labels and its zoomed part
            for wd in (w.panel_dots, w.panel_diff, w.panel_ticks):
                wd.setToolTip("Only a fit panel (observed and calculated curves) has this part")
            return
        if every:                                                     # every fit panel at once: a box is ticked when all of them have that part on
            pf_ = __import__("paper_figures")
            ts = [bool(sp.composed_panel_value(it, k_, "ticks", None)) for k_ in fit_keys]
            for wd, on_, en_, tip in ((w.panel_dots, all(sp.composed_panel_value(it, k_, "obs_style", pf_.OBS_STYLE) != "line" for k_ in fit_keys), True, "The observed curve of every fit panel as dots, or as a line"),
                                      (w.panel_diff, all(bool(sp.composed_panel_value(it, k_, "show_diff", True)) for k_ in fit_keys), True, "The difference row of every fit panel - on or off"),
                                      (w.panel_ticks, any(ts) and all(bool(sp.composed_panel_value(it, k_, "show_ticks", True)) for k_, t_ in zip(fit_keys, ts) if t_), any(ts), "The phase tick rows of every fit panel - on or off")):
                wd.setEnabled(bool(en_)); wd.setToolTip(tip); wd.blockSignals(True); wd.setChecked(bool(en_ and on_)); wd.blockSignals(False)
            return
        w.panel_dots.blockSignals(True); w.panel_dots.setChecked(sp.composed_panel_value(it, key, "obs_style", __import__("paper_figures").OBS_STYLE) != "line"); w.panel_dots.blockSignals(False)
        w.panel_diff.blockSignals(True); w.panel_diff.setChecked(bool(sp.composed_panel_value(it, key, "show_diff", True))); w.panel_diff.blockSignals(False)
        has_ticks = bool(sp.composed_panel_value(it, key, "ticks", None))
        w.panel_ticks.setEnabled(has_ticks)
        w.panel_ticks.setToolTip("The rows of small vertical marks under the fit: one row per phase, a mark at each of its reflections (Bragg positions). Off: they are left out, for this panel only" if has_ticks else "This panel has no phase tick rows (reflection marks) to switch")
        w.panel_ticks.blockSignals(True); w.panel_ticks.setChecked(has_ticks and bool(sp.composed_panel_value(it, key, "show_ticks", True))); w.panel_ticks.blockSignals(False)

    def sketch(self):
        import sketch_pad
        return sketch_pad.open_pad(self.w)


class EditDialog(QDialog):
    """Edit this graph (right click on it): everything about its look in one window, as Plot Details in Origin. Apply / OK make one
    step that Ctrl+Z undoes; Cancel changes nothing. No number of your data is changed."""
    def __init__(self, rb, it):
        from PySide6.QtWidgets import QTabWidget, QFormLayout, QTableWidget, QTableWidgetItem, QHeaderView
        super().__init__(rb.w)
        self.rb, self.it = rb, it
        self.setWindowTitle("Edit this graph - " + it.title.strip()[:60]); self.resize(620, 520)
        f0 = copy.deepcopy(getattr(it, "fmt", None) or {}); self.f0 = f0
        v = QVBoxLayout(self)
        self.tabs = QTabWidget(); v.addWidget(self.tabs, 1)
        # titles
        t = QWidget(); fl = QFormLayout(t)
        sp_ = it.spec
        self.e_title = QLineEdit(f0.get("title") if f0.get("title") is not None else str(sp_.get("title", "")))
        self.e_x = QLineEdit(f0.get("xtitle") or str(sp_.get("xname", "")))
        self.e_y = QLineEdit(f0.get("ytitle") or next((str(p.get("yname")) for p in sp_.get("panels", []) if str(p.get("yname", "")).strip()), ""))
        self.c_hide = QCheckBox("Hide the title"); self.c_hide.setChecked(bool(f0.get("hide_title")))
        fl.addRow("Graph title", self.e_title); fl.addRow("x axis title", self.e_x); fl.addRow("y axis title", self.e_y); fl.addRow("", self.c_hide)
        row = QHBoxLayout()
        for txt, mark in (("x² superscript", "^"), ("x₂ subscript", "_")):
            b = QPushButton(txt); b.clicked.connect(lambda _c=False, mk=mark: self.wrap(mk)); row.addWidget(b)
        row.addStretch(1); fl.addRow("Selected letters", row)
        fl.addRow(QLabel("Select letters in a title and press x² or x₂ (written ^{..} and _{..}; real superscript and subscript in the graph and in Origin).", objectName="soft", wordWrap=True))
        self.tabs.addTab(t, "Titles")
        # text
        t = QWidget(); fl = QFormLayout(t)
        self.txt = copy.deepcopy(f0.get("text") or {})
        self.r_role = QComboBox(); self.r_role.addItems(list(ROLE_TEXT.values())); fl.addRow("Text", self.r_role)
        self.r_family = QComboBox(); self.r_family.setEditable(True); self.r_family.addItems([""] + sp.FONT_FAMILIES); fl.addRow("Font", self.r_family)
        self.r_size = QComboBox(); self.r_size.setEditable(True); self.r_size.addItems([""] + SIZES); fl.addRow("Size (pt)", self.r_size)
        self.r_bold = QComboBox(); self.r_bold.addItems(["As the app draws it", "Bold", "Normal"]); fl.addRow("Weight", self.r_bold)
        self.r_italic = QCheckBox("Italic"); fl.addRow("", self.r_italic)
        self.r_col = QPushButton("Colour…"); self.r_col.clicked.connect(lambda: self.pick("text")); fl.addRow("Colour", self.r_col)
        self._role_prev = 0
        self.r_role.currentIndexChanged.connect(self.role_changed); self.load_role(0)
        self.tabs.addTab(t, "Text")
        # axes
        t = QWidget(); fl = QFormLayout(t)
        xs, ys = sp_.get("xlim") or (None, None), (sp_.get("panels") or [{}])[0].get("ylim") or (None, None)
        xl, yl = f0.get("xlim") or [None, None], f0.get("ylim") or [None, None]
        self.a_x0, self.a_x1, self.a_y0, self.a_y1 = (QLineEdit("" if v_ is None else f"{float(v_):g}") for v_ in (xl[0], xl[1], yl[0], yl[1]))
        for e_, ph in ((self.a_x0, xs[0]), (self.a_x1, xs[1]), (self.a_y0, ys[0]), (self.a_y1, ys[1])):
            e_.setPlaceholderText("automatic" + (f" ({float(ph):.4g})" if ph is not None else ""))
        rx = QHBoxLayout(); rx.addWidget(self.a_x0); rx.addWidget(QLabel("to")); rx.addWidget(self.a_x1); fl.addRow("x from", rx)
        ry = QHBoxLayout(); ry.addWidget(self.a_y0); ry.addWidget(QLabel("to")); ry.addWidget(self.a_y1); fl.addRow("y from", ry)
        self.axis = copy.deepcopy(f0.get("axis") or {})
        self.a_col = QPushButton("Colour…"); self.a_col.clicked.connect(lambda: self.pick("axis")); fl.addRow("Axis colour", self.a_col)
        self.a_w = QDoubleSpinBox(); self.a_w.setRange(0, 6); self.a_w.setSingleStep(0.25); self.a_w.setSpecialValueText("automatic"); self.a_w.setSuffix(" pt")
        self.a_w.setValue(float(self.axis.get("width") or 0)); fl.addRow("Axis weight", self.a_w)
        self.tabs.addTab(t, "Axes")
        # curves
        t = QWidget(); vl = QVBoxLayout(t)
        labs = ["All curves"] + list(dict.fromkeys(str(c.get("label")) for p in sp_.get("panels", []) for c in p.get("curves", []) if not str(c.get("label", "")).startswith("_")))
        self.lines = copy.deepcopy(f0.get("lines") or {})
        self.tab = QTableWidget(len(labs), 3); self.tab.setHorizontalHeaderLabels(["Curve", "Colour", "Weight (pt)"]); self.tab.verticalHeader().hide()
        self.tab.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.curve_keys = []
        for r, lab in enumerate(labs):
            key = "*" if r == 0 else lab; self.curve_keys.append(key)
            self.tab.setItem(r, 0, QTableWidgetItem(lab))
            b = QPushButton(self.lines.get(key, {}).get("colour") or "automatic"); b.clicked.connect(lambda _c=False, k=key, b=b: self.pick_line(k, b)); self.tab.setCellWidget(r, 1, b)
            sw = QDoubleSpinBox(); sw.setRange(0, 10); sw.setSingleStep(0.25); sw.setSpecialValueText("automatic"); sw.setValue(float(self.lines.get(key, {}).get("width") or 0))
            sw.valueChanged.connect(lambda val, k=key: self.lines.setdefault(k, {}).__setitem__("width", val or None)); self.tab.setCellWidget(r, 2, sw)
        vl.addWidget(self.tab)
        self.tabs.addTab(t, "Curves")
        # layout and look
        t = QWidget(); fl = QFormLayout(t)
        self.l_leg = QComboBox(); self.l_leg.addItems(["Automatic", "On", "Off"]); self.l_leg.setCurrentIndex({None: 0, "on": 1, "off": 2}.get(f0.get("legend"), 0)); fl.addRow("Legend", self.l_leg)
        self.l_look = QComboBox(); self.l_look.addItems(["(keep)"] + [n for n, _t, _f in LOOKS]); fl.addRow("Look", self.l_look)
        xrd = str(getattr(it, "kind", "")).startswith(("XRD", "Fit"))
        self.l_zoom = QComboBox(); self.l_zoom.addItems(["As in Settings", "On", "Off"])
        self.l_zoom.setCurrentIndex(2 if f0.get("zoom_off") else 1 if (f0.get("zoom_on") or f0.get("zoom")) else 0)
        self.l_zr = QLineEdit(f"{f0['zoom'][0]:g}-{f0['zoom'][1]:g}" if f0.get("zoom") else ""); self.l_zr.setPlaceholderText("2θ range, e.g. 27-37 (empty: the app chooses)")
        if xrd:
            fl.addRow("Zoomed part", self.l_zoom); fl.addRow("Zoom range", self.l_zr)
        self.l_view = QComboBox(); self.l_view.addItems(sp.FIT_VIEWS); self.l_view.setCurrentText(sp.fit_view(it, rb.w.opt) if str(it.kind).startswith("Fit") else sp.FIT_VIEWS[0])
        if str(getattr(it, "kind", "")).startswith("Fit"):
            fl.addRow("Fit file shows", self.l_view)
        self.component_boxes = {}
        for key, label in [('markers','Show point markers'),('show_difference','Show difference / residual row'),
                           ('show_bragg','Show Bragg reflection rows'),('show_peaks','Show peak / stick panel'),('show_background','Show background / baseline')]:
            box = QCheckBox(label); box.setChecked(bool(f0.get(key, key != 'markers')))
            self.component_boxes[key] = box; fl.addRow(box)
        self.tabs.addTab(t, "Layout")
        if (getattr(it, 'spec', None) or {}).get('cols'):
            panel_button = QPushButton('Edit each graph / panel independently…')
            def open_panel_controls():
                from workspace_graph_editor import NativePanelEditor
                NativePanelEditor(rb.w, it, self).exec()
            panel_button.clicked.connect(open_panel_controls); v.addWidget(panel_button)
        self.msg = QLabel("", objectName="soft", wordWrap=True); v.addWidget(self.msg)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Apply | QDialogButtonBox.Cancel | QDialogButtonBox.Reset)
        bb.button(QDialogButtonBox.Reset).setText("Back to the app's look")
        bb.accepted.connect(lambda: (self.apply(), self.accept())); bb.rejected.connect(self.reject)
        bb.button(QDialogButtonBox.Apply).clicked.connect(self.apply)
        bb.button(QDialogButtonBox.Reset).clicked.connect(lambda: (self.rb.reset(), self.close()))
        v.addWidget(bb)

    def wrap(self, mark):
        e = next((x for x in (self.e_title, self.e_x, self.e_y) if x.hasFocus() or x.hasSelectedText()), self.e_title)
        s_, n_ = e.selectionStart(), len(e.selectedText()); t = e.text()
        if s_ < 0 or n_ == 0:
            e.insert(mark + "{}"); e.setCursorPosition(e.cursorPosition() - 1)
        else:
            e.setText(t[:s_] + mark + "{" + t[s_:s_ + n_] + "}" + t[s_ + n_:])

    def _role_key(self, i=None):
        return list(ROLE_TEXT)[self.r_role.currentIndex() if i is None else i]

    def save_role(self, i):
        st = dict(self.txt.get(self._role_key(i)) or {})
        st["family"] = self.r_family.currentText().strip() or None
        try:
            st["size"] = float(self.r_size.currentText().replace(",", ".")) if self.r_size.currentText().strip() else None
        except ValueError:
            st["size"] = None
        st["bold"] = {0: None, 1: True, 2: False}[self.r_bold.currentIndex()]
        st["italic"] = True if self.r_italic.isChecked() else None
        st = {k: v for k, v in st.items() if v is not None}
        if st: self.txt[self._role_key(i)] = st
        else: self.txt.pop(self._role_key(i), None)

    def load_role(self, i):
        st = self.txt.get(self._role_key(i)) or {}
        self.r_family.setCurrentText(st.get("family") or ""); self.r_size.setCurrentText(f"{st['size']:g}" if st.get("size") else "")
        self.r_bold.setCurrentIndex(0 if st.get("bold") is None else 1 if st["bold"] else 2); self.r_italic.setChecked(bool(st.get("italic")))
        self.r_col.setText(st.get("colour") or "Colour…")

    def role_changed(self, i):
        self.save_role(self._role_prev); self.load_role(i); self._role_prev = i

    def pick(self, what):
        c = QColorDialog.getColor(QColor(0, 0, 0), self, "Colour")
        if not c.isValid():
            return None
        hx = "#%02x%02x%02x" % (c.red(), c.green(), c.blue())
        if what == "text":
            self.txt.setdefault(self._role_key(), {})["colour"] = hx; self.r_col.setText(hx)
        else:
            self.axis["colour"] = hx; self.a_col.setText(hx)
        return hx

    def pick_line(self, key, b):
        c = QColorDialog.getColor(QColor(0, 0, 0), self, "Colour of " + ("all curves" if key == "*" else key))
        if c.isValid():
            hx = "#%02x%02x%02x" % (c.red(), c.green(), c.blue()); self.lines.setdefault(key, {})["colour"] = hx; b.setText(hx)

    def collect(self):
        """The format the window shows, as one dictionary."""
        import re as _re
        self.save_role(self.r_role.currentIndex())
        f = copy.deepcopy(self.f0)
        sp_ = self.it.spec
        app_title = str(sp_.get("title", "")) if self.f0.get("title") is None else None
        f["title"] = None if (app_title is not None and self.e_title.text() == app_title) else self.e_title.text()
        f["xtitle"] = self.e_x.text() if self.e_x.text() != str(sp_.get("xname", "")) or self.f0.get("xtitle") else None
        y0 = next((str(p.get("yname")) for p in sp_.get("panels", []) if str(p.get("yname", "")).strip()), "")
        f["ytitle"] = self.e_y.text() if self.e_y.text() != y0 or self.f0.get("ytitle") else None
        f["hide_title"] = True if self.c_hide.isChecked() else None
        f["text"] = self.txt or None
        def num(e):
            t_ = e.text().strip().replace(",", ".")
            return float(t_) if t_ else None
        x0, x1, y0_, y1 = (num(e) for e in (self.a_x0, self.a_x1, self.a_y0, self.a_y1))
        xs = sp_.get("xlim") or (None, None); ys = (sp_.get("panels") or [{}])[0].get("ylim") or (None, None)
        f["xlim"] = [x0 if x0 is not None else min(xs), x1 if x1 is not None else max(xs)] if (x0 is not None or x1 is not None) and None not in xs else None
        f["ylim"] = [y0_ if y0_ is not None else ys[0], y1 if y1 is not None else ys[1]] if (y0_ is not None or y1 is not None) and None not in ys else None
        self.axis["width"] = self.a_w.value() or None
        ax_ = {k: v for k, v in self.axis.items() if v is not None}; f["axis"] = ax_ or None
        ln = {k: {kk: vv for kk, vv in d_.items() if vv is not None} for k, d_ in self.lines.items()}; ln = {k: d_ for k, d_ in ln.items() if d_}; f["lines"] = ln or None
        f["legend"] = {0: None, 1: "on", 2: "off"}[self.l_leg.currentIndex()]
        if self.l_look.currentIndex() > 0:
            lk = LOOKS[self.l_look.currentIndex() - 1][2] or {}
            f["text"] = copy.deepcopy(lk.get("text")) if lk else None; f["axis"] = copy.deepcopy(lk.get("axis")) if lk else None; f["lines"] = copy.deepcopy(lk.get("lines")) if lk else None
        if str(getattr(self.it, "kind", "")).startswith(("XRD", "Fit")):
            m_ = _re.findall(r"(?<![\d.,])-?\d+(?:[.,]\d+)?", self.l_zr.text() or "")
            rng = sorted(float(v_.replace(",", ".")) for v_ in m_[:2]) if len(m_) >= 2 and self.l_zoom.currentIndex() == 1 else None
            f["zoom_off"] = True if self.l_zoom.currentIndex() == 2 else None
            f["zoom_on"] = True if self.l_zoom.currentIndex() == 1 and not rng else None
            f["zoom"] = rng
        if str(getattr(self.it, "kind", "")).startswith("Fit"):
            f["fit_view"] = self.l_view.currentText()
        for key, box in self.component_boxes.items(): f[key] = box.isChecked()
        return f

    def apply(self):
        r = self.rb.replace_fmt(self.it, self.collect())
        self.f0 = copy.deepcopy(getattr(self.it, "fmt", None) or {})
        self.msg.setText("Applied. Undo: Ctrl+Z." if r != "same" else "Nothing changed.")
        try:
            self.rb.xrd_bar()
        except Exception:
            pass
        return r


def install(w):
    rb = Ribbon(w)
    w.ribbon = rb
    root = w.centralWidget().layout()
    root.insertWidget(1, rb)
    rb.layout().insertWidget(0, rb.head)                               # the tabs above their buttons
    rb.set_display(rb.display, save=False)
    w.canvas.mpl_connect("button_press_event", rb.on_click)
    w.canvas.mpl_connect("motion_notify_event", rb.on_motion)
    w.canvas.mpl_connect("button_release_event", rb.on_release)
    # XRD only, beside Zoom / Pan / Select range: the zoomed part on or off (and its range), and what a fit shows between fit and difference
    from PySide6.QtWidgets import QCheckBox
    w.xrd_zoom = QCheckBox("Zoomed part"); w.xrd_zoom.setToolTip("XRD: show the zoomed part (inset) of this graph or not")
    w.xrd_zoom.toggled.connect(rb.zoom_switch)
    w.xrd_zoom_rng = QLineEdit(); w.xrd_zoom_rng.setPlaceholderText("2θ range, e.g. 27-37"); w.xrd_zoom_rng.setFixedWidth(160)
    w.xrd_zoom_rng.setToolTip("Your range for the zoomed part (Enter); empty: the app chooses the crowded region of the main peaks")
    w.xrd_zoom_rng.returnPressed.connect(lambda: (w.xrd_zoom.blockSignals(True), w.xrd_zoom.setChecked(True), w.xrd_zoom.blockSignals(False), rb.zoom_switch(True)))
    w.xrd_view = QComboBox(); w.xrd_view.addItems(sp.FIT_VIEWS)
    w.xrd_view.setToolTip("A fit file: the measured pattern with its peak labels (the basic graph), or the fit - observed, calculated, difference")
    w.xrd_view.activated.connect(lambda *_: (rb.set_fmt(fit_view=w.xrd_view.currentText()), rb.xrd_bar()))
    w.xrd_mid = QComboBox(); w.xrd_mid.addItems(sp.FIT_MIDDLE); w.xrd_mid.setToolTip("Fit: what is drawn between the fit and the difference curve")
    w.xrd_mid_lab = QLabel("Middle part:")
    w.xrd_mid.activated.connect(lambda *_: (rb.set_fmt(fit_middle=None if w.xrd_mid.currentIndex() == 0 else w.xrd_mid.currentText()), rb.xrd_bar()))
    gt = getattr(w, "graph_tools", None)
    if gt is not None:                                           # XRD only: a row of its own under Zoom / Pan / Select range (nothing is squeezed)
        from PySide6.QtWidgets import QHBoxLayout as _HB
        xr = _HB(); xr.setSpacing(6)
        w.peak_labels_cb = QCheckBox("Peak labels")
        w.peak_labels_cb.setToolTip("This graph with the labels on its peaks (bands, steps) or without them. The curves and the data stay as they are; the picture, the files and the drawing in Origin all follow this switch")
        w.peak_labels_cb.toggled.connect(lambda on: rb.set_peak_labels(on)); w.peak_labels_cb.setVisible(False)
        for wd in (w.xrd_zoom, w.xrd_zoom_rng, w.peak_labels_cb, w.xrd_view, w.xrd_mid_lab, w.xrd_mid):
            xr.addWidget(wd)
        xr.addStretch(1)
        host = gt.parentWidget().layout() if gt.parentWidget() is not None else None
        if host is not None:
            k = next((i for i in range(host.count()) if host.itemAt(i).layout() is gt), 0)
            host.insertLayout(k + 1, xr)
        w.xrd_row = xr
    # a figure of several panels (Fig_C, Fig_D ...): pick one panel, change it alone
    w.panel_lab = QLabel("Panel:")
    w.panel_combo = QComboBox(); w.panel_combo.setToolTip("Which panel of this figure the three settings beside it change")
    w.panel_combo.currentIndexChanged.connect(lambda *_: rb.composed_bar())
    w.panel_zoom_cb = QCheckBox("Zoomed part")
    w.panel_zoom_cb.toggled.connect(lambda on: rb.set_panel_zoom(on))
    w.panel_zoom_rng = QLineEdit(); w.panel_zoom_rng.setPlaceholderText("range, e.g. 31-35"); w.panel_zoom_rng.setFixedWidth(120)
    w.panel_zoom_rng.setToolTip("The 2θ range of the zoomed part of this panel (or of all panels): type it and press Enter - a panel without a zoomed part gets one")
    w.panel_zoom_rng.returnPressed.connect(lambda: rb.set_panel_zoom_range(w.panel_zoom_rng.text()))
    w.panel_dots = QCheckBox("Observed as dots"); w.panel_dots.setToolTip("On: the observed curve of this panel is drawn as dots (open circles) with a solid calculated line. Off: a plain line, with the calculated curve dashed over it")
    w.panel_dots.toggled.connect(lambda on: rb.set_panel_fmt(w.panel_combo.currentText(), obs_style="dots" if on else "line"))
    w.panel_diff = QCheckBox("Difference row"); w.panel_diff.setToolTip("Off: the difference (observed - calculated) row is left out, for this panel only")
    w.panel_diff.toggled.connect(lambda on: rb.set_panel_fmt(w.panel_combo.currentText(), show_diff=None if on else False))
    w.panel_ticks = QCheckBox("Phase tick rows"); w.panel_ticks.setToolTip("The rows of small vertical marks under the fit: one row per phase, a mark at each of its reflections (Bragg positions). Off: they are left out, for this panel only")
    w.panel_ticks.toggled.connect(lambda on: rb.set_panel_fmt(w.panel_combo.currentText(), show_ticks=None if on else False))
    w.panel_labels = QCheckBox("Peak labels"); w.panel_labels.setToolTip("The labels on the peaks of this panel, on or off")
    w.panel_labels.toggled.connect(lambda on: rb.set_panel_labels(on))
    if gt is not None and host is not None:
        pr = _HB(); pr.setSpacing(6)
        for wd in (w.panel_lab, w.panel_combo, w.panel_zoom_cb, w.panel_zoom_rng, w.panel_dots, w.panel_diff, w.panel_ticks, w.panel_labels):
            pr.addWidget(wd)
        pr.addStretch(1)
        k2 = next((i for i in range(host.count()) if host.itemAt(i).layout() is xr), k + 1)
        host.insertLayout(k2 + 1, pr)
        w.panel_row = pr
        for wd in (w.panel_lab, w.panel_combo, w.panel_zoom_cb, w.panel_zoom_rng, w.panel_dots, w.panel_diff, w.panel_ticks, w.panel_labels):
            wd.setVisible(False)
    w.list.currentRowChanged.connect(lambda *_: (rb.show_state(), rb.xrd_bar(), rb.composed_bar(), rb.labels_bar()))
    rb.show_state(); rb.xrd_bar(); rb.composed_bar(); rb.labels_bar()
    return rb
