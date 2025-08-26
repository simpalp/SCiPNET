import sys
import io
import contextlib
import re
from PySide6 import QtCore, QtGui, QtWidgets
from .terminal import FoundationTerminal, banner
from .puzzles import describe_puzzle


APP_TITLE = "SCiPNET"

class CheatDialog(QtWidgets.QDialog):
    def __init__(self, engine: FoundationTerminal, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cheat / Testing Tools")
        self.engine = engine
        self.resize(840, 620)

        tabs = QtWidgets.QTabWidget(self)
        # Level tab
        levelTab = QtWidgets.QWidget()
        f = QtWidgets.QFormLayout(levelTab)
        self.levelSpin = QtWidgets.QSpinBox(self)
        self.levelSpin.setRange(0, 7)
        self.levelSpin.setValue(engine.state.clearance)
        btnSet = QtWidgets.QPushButton("Set Level")
        btnSet.clicked.connect(self._apply_level)
        f.addRow("Clearance Level:", self.levelSpin)
        f.addRow(btnSet)

        # Suspicion tab
        suspTab = QtWidgets.QWidget()
        sLay = QtWidgets.QVBoxLayout(suspTab)
        self.suspSlider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.suspSlider.setRange(0, 100)
        self.suspSlider.setValue(engine.state.suspicion)
        sLay.addWidget(QtWidgets.QLabel("Threat / Suspicion"))
        sLay.addWidget(self.suspSlider)
        btnRow = QtWidgets.QHBoxLayout()
        inc5 = QtWidgets.QPushButton("+5")
        dec5 = QtWidgets.QPushButton("-5")
        inc20 = QtWidgets.QPushButton("+20")
        reset = QtWidgets.QPushButton("Reset (0)")
        for b in (dec5, inc5, inc20, reset):
            btnRow.addWidget(b)
        sLay.addLayout(btnRow)
        def apply_slider():
            self.engine._set_suspicion(self.suspSlider.value())
        self.suspSlider.valueChanged.connect(apply_slider)
        dec5.clicked.connect(lambda: self._bump_susp(-5))
        inc5.clicked.connect(lambda: self._bump_susp(+5))
        inc20.clicked.connect(lambda: self._bump_susp(+20))
        reset.clicked.connect(lambda: self._set_susp(0))

        # Hints/solutions tab
        helpTab = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(helpTab)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderLabels(["Path", "Type", "How", "Solution"]) 
        self._populate_hints()
        self.tree.header().setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        self.tree.setWordWrap(True)
        v.addWidget(self.tree)
        btns = QtWidgets.QHBoxLayout()
        btnCopy = QtWidgets.QPushButton("Copy Selected Solution")
        btnRefresh = QtWidgets.QPushButton("Refresh List")
        btns.addWidget(btnCopy)
        btns.addWidget(btnRefresh)
        v.addLayout(btns)
        btnCopy.clicked.connect(self._copy_solution)
        btnRefresh.clicked.connect(self._populate_hints)

        tabs.addTab(levelTab, "Level")
        tabs.addTab(suspTab, "Suspicion")
        tabs.addTab(helpTab, "Hints & Solutions")

        lay = QtWidgets.QVBoxLayout(self)
        lay.addWidget(tabs)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def _apply_level(self):
        lvl = int(self.levelSpin.value())
        self.engine.state.clearance = max(0, min(7, lvl))
        if lvl >= 1:
            self.engine.state.keys.add('L1')
        if lvl >= 2:
            self.engine.state.keys.add('L2')
        self.engine.repo.on_clearance_change(self.engine.state.clearance)
        QtWidgets.QMessageBox.information(self, "Cheat", f"Set to {self.engine.state.clearance_name()}")
        # Refresh hints based on new access
        self._populate_hints()

    def _bump_susp(self, delta: int):
        self.engine._set_suspicion(self.engine.state.suspicion + delta)
        self.suspSlider.setValue(self.engine.state.suspicion)

    def _set_susp(self, val: int):
        self.engine._set_suspicion(val)
        self.suspSlider.setValue(self.engine.state.suspicion)

    def _populate_hints(self):
        self.tree.clear()
        files = self.engine.repo.list_puzzle_files(7)  # show all puzzles for help
        # Group by directory path
        by_dir = {}
        for f in files:
            by_dir.setdefault(f['path'], []).append(f)
        for dpath in sorted(by_dir.keys()):
            parent = QtWidgets.QTreeWidgetItem([dpath, "", "", ""])
            self.tree.addTopLevelItem(parent)
            for f in sorted(by_dir[dpath], key=lambda x: x['filename'].lower()):
                desc = describe_puzzle(f['puzzle']) if f.get('puzzle') else {'type':'None','how':'','solution':''}
                child = QtWidgets.QTreeWidgetItem([
                    f"{f['filename']}",
                    desc.get('type',''),
                    desc.get('how',''),
                    desc.get('solution','')
                ])
                parent.addChild(child)
        self.tree.expandAll()

    def _copy_solution(self):
        item = self.tree.currentItem()
        if not item or not item.parent():
            return
        sol = item.text(3)
        if not sol:
            return
        QtWidgets.QApplication.clipboard().setText(sol)
        QtWidgets.QMessageBox.information(self, "Copied", "Solution copied to clipboard.")


class TerminalWidget(QtWidgets.QWidget):
    clearanceChanged = QtCore.Signal(int)

    def __init__(self, parent=None, engine: FoundationTerminal | None = None):
        super().__init__(parent)
        self.text = QtWidgets.QPlainTextEdit(self)
        self.text.setReadOnly(True)
        self.text.setStyleSheet(
            """
            QPlainTextEdit {
                background: #0b0f13; color: #a8ff60; font-family: 'Fira Code', monospace; font-size: 12pt;
                border: 1px solid #1a222b; border-radius: 4px;
            }
            """
        )
        self.input = QtWidgets.QLineEdit(self)
        self.input.setPlaceholderText("Type a command... (help)")
        self.input.returnPressed.connect(self._on_enter)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.setSpacing(6)
        layout.addWidget(self.text, 1)
        layout.addWidget(self.input, 0)

        # Engine
        self.engine = engine or FoundationTerminal()
        # Hooks for UI integration
        self.engine.on_cheat = self._open_cheat
        self.engine.on_suspicion_changed = self._on_suspicion
        self.engine.on_hack = self._hack_dialog
        # Event callback set by MainWindow
        self.on_event = None
        # Print initial banner
        self._write_line(banner())

    def _open_cheat(self, engine):
        dlg = CheatDialog(engine, self)
        dlg.exec()

    def clear_terminal(self):
        self.text.clear()

    def _write_line(self, s: str = ""):
        if not s:
            self.text.appendPlainText("")
        else:
            self.text.appendPlainText(s)
        self.text.verticalScrollBar().setValue(self.text.verticalScrollBar().maximum())

    def write_thought(self, line: str):
        frag = f"[THOUGHT] {line}"
        fmt = QtGui.QTextCharFormat()
        fmt.setForeground(QtGui.QColor('#d07cff'))
        fmt.setFontFamily('JetBrains Mono, Fira Code, monospace')
        fmt.setFontItalic(True)
        fmt.setFontPointSize(12)
        cursor = self.text.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        cursor.insertText(frag + "\n", fmt)
        self.text.verticalScrollBar().setValue(self.text.verticalScrollBar().maximum())

    def _emit_event(self, text: str):
        if callable(self.on_event):
            try:
                self.on_event(text)
            except Exception:
                pass

    def _sanitize(self, s: str) -> str:
        return s.replace("\x1b[2J\x1b[H", "")

    def _exec_engine(self, cmd: str) -> str:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            handled = self.engine.handle_command(cmd)
        out = buf.getvalue()
        out = self._sanitize(out)
        if not handled and cmd.lower() not in ("exit", "quit", "logout", "disconnect"):
            if not out.strip():
                out = "Unknown command. Type 'help'.\n"
        return out

    def execute(self, cmd: str, echo: bool = True):
        if not cmd:
            return
        prev_clearance = self.engine.state.clearance
        low = cmd.strip().lower()
        # For file viewing/opening, clear first and suppress echo so only the file/prompt is shown
        if low.startswith("open ") or low.startswith("cat "):
            self.clear_terminal()
            out = self._exec_engine(cmd)
            for line in out.rstrip("\n").splitlines():
                if line.startswith("\x1b[35m[THOUGHT]") or line.startswith("[THOUGHT]"):
                    self.write_thought(re.sub(r'\x1b\[[0-9;]*m', '', line.split('] ',1)[-1]))
                else:
                    self._write_line(line)
            # emit clearance change if it occurred
            if self.engine.state.clearance != prev_clearance:
                self.clearanceChanged.emit(self.engine.state.clearance)
            return
        if echo:
            self._write_line(f"> {cmd}")
        self._emit_event(f"Command: {cmd}")
        if low in ("exit", "quit", "logout", "disconnect"):
            self._write_line("Session terminated.")
            QtWidgets.QApplication.instance().quit()
            return
        if low in ("clear", "cls"):
            self.text.clear()
            self._write_line(banner())
            return
        out = self._exec_engine(cmd)
        for line in out.rstrip("\n").splitlines():
            if line.startswith("\x1b[35m[THOUGHT]") or line.startswith("[THOUGHT]"):
                self.write_thought(re.sub(r'\x1b\[[0-9;]*m', '', line.split('] ',1)[-1]))
            else:
                self._write_line(line)
        if self.engine.state.clearance != prev_clearance:
            self.clearanceChanged.emit(self.engine.state.clearance)

    def _on_enter(self):
        cmd = self.input.text()
        self.input.clear()
        self.execute(cmd, echo=True)

    # Threat / hack integration
    suspicionChanged = QtCore.Signal(int)

    def _on_suspicion(self, level: int):
        self.suspicionChanged.emit(level)

    def _hack_dialog(self, engine: FoundationTerminal, text: str, time_limit: float) -> bool:
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Intrusion Countermeasure")
        dlg.setModal(True)
        lay = QtWidgets.QVBoxLayout(dlg)
        lab = QtWidgets.QLabel(f"Type within {int(time_limit)}s:")
        lab.setStyleSheet("color:#ff8a8a")
        lay.addWidget(lab)
        target = QtWidgets.QLabel(text)
        target.setStyleSheet("color:#ffd27f; font: 700 12pt 'Fira Sans';")
        lay.addWidget(target)
        entry = QtWidgets.QLineEdit()
        entry.setPlaceholderText("Type exactly...")
        lay.addWidget(entry)
        pb = QtWidgets.QProgressBar()
        pb.setRange(0, int(time_limit*10))
        pb.setValue(pb.maximum())
        lay.addWidget(pb)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Cancel)
        lay.addWidget(btns)
        btns.rejected.connect(dlg.reject)
        ok = {'done': False}

        timer = QtCore.QTimer(dlg)
        timer.setInterval(100)
        start = QtCore.QTime.currentTime()

        def tick():
            elapsed = start.msecsTo(QtCore.QTime.currentTime())
            remain = max(0, int(time_limit*1000 - elapsed))
            pb.setValue(remain//100)
            if remain <= 0:
                timer.stop()
                dlg.done(0)
        timer.timeout.connect(tick)
        timer.start()

        def on_return():
            if entry.text() == text and pb.value() > 0:
                ok['done'] = True
                dlg.accept()
            else:
                dlg.reject()
        entry.returnPressed.connect(on_return)

        res = dlg.exec()
        return bool(res and ok['done'])


class InfoPanel(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(4,4,4,4)
        title = QtWidgets.QLabel("SCiPNET")
        title.setStyleSheet("color:#8be36a; font: 700 14pt 'Orbitron','Fira Sans','Segoe UI'; letter-spacing:2px;")
        v.addWidget(title)

        # Threat radar (animated dial)
        radarBox = QtWidgets.QGroupBox("THREAT RADAR")
        radarBox.setStyleSheet("QGroupBox{color:#9ad47a; border:1px solid #1f2a33; margin-top:8px;} QGroupBox::title{ left:8px; padding:0 4px;}")
        rLay = QtWidgets.QVBoxLayout(radarBox)
        self.radar = QtWidgets.QDial()
        self.radar.setNotchesVisible(True)
        self.radar.setRange(0, 100)
        self.radar.setValue(0)
        self.radar.setEnabled(False)
        rLay.addWidget(self.radar)
        v.addWidget(radarBox)

        # Hume meter
        meterBox = QtWidgets.QGroupBox("HUME METER")
        meterBox.setStyleSheet("QGroupBox{color:#9ad47a; border:1px solid #1f2a33; margin-top:8px;} QGroupBox::title{ subcontrol-origin: margin; left:8px; padding:0 4px;}")
        mLay = QtWidgets.QHBoxLayout(meterBox)
        self.hume = QtWidgets.QProgressBar()
        self.hume.setOrientation(QtCore.Qt.Vertical)
        self.hume.setRange(0, 100)
        self.hume.setValue(78)
        self.hume.setTextVisible(False)
        self.hume.setFixedWidth(18)
        self.hume.setStyleSheet("QProgressBar{background:#0b0f13;border:1px solid #28323e;} QProgressBar::chunk{background:#79ff5f;}")
        mLay.addWidget(self.hume)
        v.addWidget(meterBox)

        # Displaying file
        self.displaying = QtWidgets.QLabel("DISPLAYING: —")
        self.displaying.setStyleSheet("color:#9ab4c7; font: 10pt 'Fira Sans';")
        v.addWidget(self.displaying)

        # Event log
        logBox = QtWidgets.QGroupBox("EVENT LOG")
        logBox.setStyleSheet("QGroupBox{color:#9ad47a; border:1px solid #1f2a33; margin-top:8px;} QGroupBox::title{ left:8px; padding:0 4px;}")
        lLay = QtWidgets.QVBoxLayout(logBox)
        self.log = QtWidgets.QListWidget()
        self.log.setStyleSheet("QListWidget{background:#0b0f13; color:#cfead0; border:1px solid #28323e;}")
        lLay.addWidget(self.log)
        v.addWidget(logBox, 1)

        v.addStretch(1)

        # timer for hume
        self._hume_timer = QtCore.QTimer(self)
        self._hume_timer.timeout.connect(self._tick)
        self._hume_timer.start(1200)

    def _tick(self):
        val = self.hume.value()
        rng = QtCore.QRandomGenerator.global_()
        delta = int(rng.bounded(0, 7)) - 3  # -3..+3
        nv = max(0, min(100, val + delta))
        self.hume.setValue(nv)

    def set_display(self, text: str):
        self.displaying.setText(f"DISPLAYING: {text}")

    def add_event(self, text: str):
        self.log.addItem(text)
        self.log.scrollToBottom()
        if self.log.count() > 200:
            self.log.takeItem(0)

    def set_threat(self, val: int):
        self.radar.setValue(int(val))
        # color pulse based on thresholds
        if val >= 70:
            self.radar.setStyleSheet("QDial{background:#2b0f11;border:2px solid #ff6670;border-radius:60px;}")
        else:
            self.radar.setStyleSheet("")


class FileExplorer(QtWidgets.QWidget):
    fileActivated = QtCore.Signal(dict)

    def __init__(self, engine: FoundationTerminal, parent=None):
        super().__init__(parent)
        self.engine = engine
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(4,4,4,4)
        hdr = QtWidgets.QLabel("FILE PATH")
        hdr.setStyleSheet("color:#9ad47a; font: 700 10pt 'Fira Sans';")
        v.addWidget(hdr)
        self.pathLabel = QtWidgets.QLabel("/")
        self.pathLabel.setStyleSheet("color:#9ab4c7;")
        v.addWidget(self.pathLabel)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderLabels(["Name", "Type"])    
        self.tree.setStyleSheet("QTreeWidget{background:#0b0f13;color:#cfead0;border:1px solid #28323e;} QHeaderView::section{background:#0f141a;color:#7fbf6c;border:none;}")
        self.tree.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tree.header().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        self.tree.itemDoubleClicked.connect(self._on_item)
        v.addWidget(self.tree, 1)
        btns = QtWidgets.QHBoxLayout()
        btnRefresh = QtWidgets.QPushButton("Refresh")
        btnRefresh.clicked.connect(self.refresh)
        btns.addWidget(btnRefresh)
        v.addLayout(btns)
        self.refresh()

    def _icon_for(self, typ: str, name: str) -> QtGui.QIcon:
        pm = QtGui.QPixmap(16,16)
        pm.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(pm)
        color = QtGui.QColor('#6fbf73') if typ=='file' else QtGui.QColor('#6aa2e8')
        if typ == 'puzzle':
            color = QtGui.QColor('#ffd27f')
        p.setPen(QtGui.QPen(QtGui.QColor('#1f2a33')))
        p.setBrush(color)
        # simple shape
        if typ == 'dir':
            p.drawRect(1,3,14,10)
        elif typ == 'puzzle':
            p.drawEllipse(2,2,12,12)
        else:
            p.drawRoundedRect(2,2,12,12,2,2)
        p.end()
        return QtGui.QIcon(pm)

    def refresh(self):
        self.tree.clear()
        self.pathLabel.setText("/root")
        dir_items = {'/': QtWidgets.QTreeWidgetItem(["root", "dir"])}
        dir_items['/'].setIcon(0, self._icon_for('dir','root'))
        self.tree.addTopLevelItem(dir_items['/'])
        dirs = sorted(self.engine.repo.dirs)
        for d in sorted(dirs, key=lambda x: (x.count('/'), x)):
            if d == '/':
                continue
            parent_path = '/' if d.count('/') <= 1 else '/' + '/'.join([p for p in d.strip('/').split('/')[:-1]]) + '/'
            parent_item = dir_items.get(parent_path)
            item = QtWidgets.QTreeWidgetItem([d.strip('/').split('/')[-1], "dir"])
            item.setIcon(0, self._icon_for('dir', item.text(0)))
            if parent_item:
                parent_item.addChild(item)
            else:
                self.tree.addTopLevelItem(item)
            dir_items[d] = item
        files = [f for f in self.engine.repo.files if f['required_clearance'] <= self.engine.state.clearance]
        for f in files:
            parent = dir_items.get(f['path'])
            if not parent:
                continue
            typ = 'puzzle' if f.get('puzzle') else 'file'
            ch = QtWidgets.QTreeWidgetItem([f['filename'], typ])
            ch.setData(0, QtCore.Qt.UserRole, f)
            ch.setIcon(0, self._icon_for(typ, f['filename']))
            parent.addChild(ch)
        self.tree.expandToDepth(2)

    def _on_item(self, item: QtWidgets.QTreeWidgetItem):
        f = item.data(0, QtCore.Qt.UserRole)
        if not f:
            return
        self.fileActivated.emit(f)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setMinimumSize(1100, 720)
        self._apply_theme()

        # Shared engine
        self.engine = FoundationTerminal()

        # Widgets
        self.term = TerminalWidget(self, engine=self.engine)
        self.info = InfoPanel(self)
        self.explorer = FileExplorer(self.engine, self)
        self.explorer.fileActivated.connect(self._open_from_explorer)

        # Wire event log and threat level
        self.term.on_event = self.info.add_event
        self.term.suspicionChanged.connect(self.info.set_threat)
        self.term.clearanceChanged.connect(self._on_clearance_changed)

        # Layout with splitters
        hsplit = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        hsplit.addWidget(self.explorer)
        hsplit.addWidget(self.term)
        hsplit.addWidget(self.info)
        hsplit.setStretchFactor(0, 0)
        hsplit.setStretchFactor(1, 1)
        hsplit.setStretchFactor(2, 0)
        self.setCentralWidget(hsplit)

        self._add_toolbar()
        # Provide GUI hooks for engine
        self.engine.on_glitch_minigame = self._glitch_minigame
        self.engine.on_vendor = self._vendor_dialog

    def _on_clearance_changed(self, lvl: int):
        """Refresh UI when clearance level changes"""
        try:
            self.info.add_event(f"Clearance updated: {self.engine.state.clearance_name()}")
        except Exception:
            pass
        self.explorer.refresh()

    def _apply_theme(self):
        pal = self.palette()
        pal.setColor(QtGui.QPalette.Window, QtGui.QColor(8,12,16))
        pal.setColor(QtGui.QPalette.WindowText, QtGui.QColor(168,255,96))
        pal.setColor(QtGui.QPalette.Base, QtGui.QColor(11,15,19))
        pal.setColor(QtGui.QPalette.Text, QtGui.QColor(207,234,208))
        self.setPalette(pal)
        self.setStyleSheet(
            """
            QMainWindow{background:#080c10;}
            QToolBar{background:#0f141a; border-bottom:1px solid #1f2a33;}
            QLineEdit{background:#0b0f13; color:#cfead0; border:1px solid #28323e; padding:6px;}
            QPushButton{background:#16202a; color:#cfead0; border:1px solid #2a3541; padding:6px;}
            QPushButton:hover{background:#1b2631;}
            """
        )

    def _open_from_explorer(self, f: dict):
        self.info.set_display(f"{f['path']}{f['filename']}")
        # Clear UI before showing file; do not print banner
        self.term.clear_terminal()
        if f.get('puzzle') and f['id'] not in self.engine.state.solved:
            self.term.execute(f"open {f['path']}{f['filename']}")
        else:
            self.term.execute(f"cat {f['path']}{f['filename']}")

    def _open_cheat_and_refresh(self):
        self.term._open_cheat(self.engine)
        self.explorer.refresh()

    def _add_toolbar(self):
        tb = QtWidgets.QToolBar("SCiPNET", self)
        tb.setMovable(False)
        # Left-side nav labels
        lbl = QtWidgets.QLabel("TERMINAL  |  SITE OVERVIEW  |  DATABASE")
        lbl.setStyleSheet("color:#7fbf6c; font: 600 10pt 'Fira Sans';")
        tb.addWidget(lbl)
        tb.addSeparator()
        actCheat = QtGui.QAction("Cheat", self)
        actCheat.setToolTip("Open cheat/testing menu")
        actCheat.triggered.connect(self._open_cheat_and_refresh)
        tb.addAction(actCheat)
        actGlitch = QtGui.QAction("Glitch", self)
        actGlitch.setToolTip("Search for a glitch minigame")
        actGlitch.triggered.connect(lambda: self.term.execute("glitch", echo=False))
        tb.addAction(actGlitch)
        actVendor = QtGui.QAction("Vendor", self)
        actVendor.setToolTip("Visit SCP-404-V")
        actVendor.triggered.connect(lambda: self.term.execute("vendor", echo=False))
        tb.addAction(actVendor)
        actClear = QtGui.QAction("Clear", self)
        actClear.triggered.connect(lambda: self.term.execute("clear", echo=False))
        tb.addAction(actClear)
        self.addToolBar(QtCore.Qt.TopToolBarArea, tb)

    # Simple Flow-like minigame placeholder: returns awarded corrupt files count
    def _glitch_minigame(self, engine: FoundationTerminal) -> int:
        # Flow-style puzzle: connect N colored pairs on a grid without crossing paths
        size = 6  # grid size
        rng = QtCore.QRandomGenerator.global_()
        # Limit pairs to a solvable density
        max_pairs = min(8, (size * size) // 3)
        pairs = int(rng.bounded(3, max_pairs + 1))  # 3..max_pairs

        # Helper utilities outside UI to build a solvable layout
        def neighbors(rc):
            r,c = rc
            for dr,dc in ((1,0),(-1,0),(0,1),(0,-1)):
                nr, nc = r+dr, c+dc
                if 0 <= nr < size and 0 <= nc < size:
                    yield (nr,nc)

        def manhattan(a,b):
            return abs(a[0]-b[0]) + abs(a[1]-b[1])

        # Attempt to generate endpoints and solve them; retry with fewer pairs if needed
        def generate_solvable():
            nonlocal pairs
            attempts = 0
            while pairs >= 2 and attempts < 40:
                attempts += 1
                # Random endpoints
                coords = []
                taken = set()
                def rand_cell():
                    return (int(rng.bounded(size)), int(rng.bounded(size)))
                for i in range(pairs):
                    a = rand_cell()
                    while a in taken:
                        a = rand_cell()
                    taken.add(a)
                    b = rand_cell()
                    tries = 0
                    while (b in taken or manhattan(a,b) < 2) and tries < 128:
                        b = rand_cell(); tries += 1
                    taken.add(b)
                    coords.append((a,b))
                # Backtracking solver
                order = sorted(range(pairs), key=lambda i: manhattan(coords[i][0], coords[i][1]))
                occupied = set()
                endpoints = {p for ab in coords for p in ab}
                paths = {i: [coords[i][0]] for i in range(pairs)}
                expanded_cap = 25000
                expanded = 0

                def dfs_route(idx: int) -> bool:
                    nonlocal expanded
                    if expanded > expanded_cap:
                        return False
                    if idx >= len(order):
                        return True
                    i = order[idx]
                    start, goal = coords[i]
                    stack = [(start, [start], set())]  # (pos, path, used)
                    seen_local = set([start])
                    def cell_free(rc):
                        return (rc not in occupied) and (rc not in endpoints or rc == goal or rc == start)
                    while stack:
                        pos, path, used = stack.pop()
                        expanded += 1
                        if expanded > expanded_cap:
                            return False
                        if pos == goal:
                            # commit path (excluding start and goal in occupied)
                            for rc in path[1:-1]:
                                occupied.add(rc)
                            paths[i] = path
                            if dfs_route(idx+1):
                                return True
                            # rollback
                            for rc in path[1:-1]:
                                occupied.discard(rc)
                            continue
                        # neighbors prioritized toward goal
                        nbrs = list(neighbors(pos))
                        nbrs.sort(key=lambda rc: manhattan(rc, goal))
                        for nb in nbrs:
                            if nb in seen_local:
                                continue
                            if not cell_free(nb):
                                continue
                            # simple pruning: avoid tight 2x2 loops by checking degree
                            seen_local.add(nb)
                            stack.append((nb, path+[nb], used))
                    return False
                if dfs_route(0):
                    return coords, paths
                # failed: try again or reduce pairs occasionally
                if attempts % 8 == 0:
                    pairs = max(2, pairs-1)
            return None, None

        coords, solution = generate_solvable()
        if not coords:
            # last resort: trivial single pair
            pairs = 2
            coords = [((0,0),(0, size-1)), ((size-1,0),(size-1,size-1))]
            solution = {0:[(0,0),(0,1),(0,2),(0,3),(0,4),(0,5)], 1:[(5,0),(5,1),(5,2),(5,3),(5,4),(5,5)]}

        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Reality Glitch — Wire Routing")
        dlg.resize(700, 800)
        lay = QtWidgets.QVBoxLayout(dlg)
        title = QtWidgets.QLabel("Connect matching endpoints. Paths cannot cross. Right-click to undo last step. Click an endpoint to start/reset that wire.")
        title.setStyleSheet("color:#ffd27f")
        lay.addWidget(title)
        grid = QtWidgets.QTableWidget(size, size)
        grid.setFixedSize(64*size, 64*size)
        grid.horizontalHeader().hide(); grid.verticalHeader().hide()
        grid.setStyleSheet("QTableWidget{background:#0b0f13;color:#cfead0;border:1px solid #28323e;}")
        for r in range(size): grid.setRowHeight(r, 62)
        for c in range(size): grid.setColumnWidth(c, 62)
        # Disable selection/edit to stop area highlighting
        grid.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        grid.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectItems)
        grid.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        grid.setFocusPolicy(QtCore.Qt.NoFocus)
        # Prefill with empty items so clicks always have an index and painting is consistent
        for r in range(size):
            for c in range(size):
                it = QtWidgets.QTableWidgetItem('')
                it.setTextAlignment(QtCore.Qt.AlignCenter)
                grid.setItem(r,c,it)
        lay.addWidget(grid)
        info = QtWidgets.QLabel("")
        lay.addWidget(info)

        # Colors and labels
        palette = [
            QtGui.QColor('#e85d6a'), QtGui.QColor('#6aa2e8'), QtGui.QColor('#ffd27f'),
            QtGui.QColor('#6fbf73'), QtGui.QColor('#d07cff'), QtGui.QColor('#9ab4c7'),
            QtGui.QColor('#ff9aa2'), QtGui.QColor('#a5ffd6'), QtGui.QColor('#c9a0dc'),
            QtGui.QColor('#f4b942'), QtGui.QColor('#6fe7dd'), QtGui.QColor('#f5a6e6'), QtGui.QColor('#b8e986')
        ]

        current = None  # active wire index
        paths = {i: [] for i in range(len(coords))}
        visited = {}  # (r,c) -> wire index (excludes endpoints)
        endpoints = {p for ab in coords for p in ab}

        def paint_cell(r,c,color,letter=''):
            it = grid.item(r,c)
            if not it:
                it = QtWidgets.QTableWidgetItem(letter)
                it.setTextAlignment(QtCore.Qt.AlignCenter)
                grid.setItem(r,c,it)
            it.setBackground(color)
            it.setText(letter)
            it.setForeground(QtGui.QBrush(QtGui.QColor('#0b0f13')))

        # Paint endpoints
        for i,(a,b) in enumerate(coords):
            col = palette[i % len(palette)]
            paint_cell(a[0], a[1], col, str((i % 13)+1))
            paint_cell(b[0], b[1], col, str((i % 13)+1))

        def neighbors_rc(r,c):
            for dr,dc in ((1,0),(-1,0),(0,1),(0,-1)):
                nr, nc = r+dr, c+dc
                if 0 <= nr < size and 0 <= nc < size:
                    yield (nr,nc)

        def goal_for(i):
            if not paths[i]:
                return None
            a,b = coords[i]
            origin = paths[i][0]
            return b if origin == a else a

        def can_step(i, r, c):
            tgt = goal_for(i)
            if tgt and (r,c) == tgt:
                return True
            if (r,c) in endpoints:
                return False
            return (r,c) not in visited

        def redraw_paths():
            for r in range(size):
                for c in range(size):
                    if (r,c) in visited:
                        i = visited[(r,c)]
                        col = palette[i % len(palette)]
                        paint_cell(r,c,col)
                    else:
                        if (r,c) not in endpoints:
                            it = grid.item(r,c)
                            if it:
                                it.setBackground(QtGui.QColor('#0b0f13'))
                                it.setText('')

        def start_wire(i, origin=None):
            nonlocal current
            current = i
            if origin is not None:
                # reset this wire starting at chosen endpoint
                # clear existing internal cells first
                to_remove = [pos for pos, idx in list(visited.items()) if idx == i]
                for rc in to_remove:
                    del visited[rc]
                paths[i] = [origin]
                redraw_paths()
            elif not paths[i]:
                paths[i] = [coords[i][0]]
            info.setText(f"Routing wire {(i % 13)+1}")

        def reset_wire(i):
            # reset to current origin
            if not paths[i]:
                return
            origin = paths[i][0]
            to_remove = [pos for pos, idx in list(visited.items()) if idx == i]
            for rc in to_remove:
                del visited[rc]
            paths[i] = [origin]
            redraw_paths()

        def step_wire(i, r, c):
            if not paths[i]:
                return
            col = palette[i % len(palette)]
            prev = paths[i][-1]
            if (r,c) not in neighbors_rc(*prev):
                return
            if not can_step(i, r, c):
                return
            paths[i].append((r,c))
            tgt = goal_for(i)
            if tgt and (r,c) != tgt:
                visited[(r,c)] = i
            paint_cell(r,c,col)
            if tgt and (r,c) == tgt:
                # advance to next unfinished wire
                for ni in range(len(coords)):
                    if not paths[ni] or goal_for(ni) not in paths[ni]:
                        start_wire(ni, origin=paths[ni][0] if paths[ni] else coords[ni][0])
                        return
                dlg.accept()

        def backtrack_or_reset(i, r, c):
            if not paths[i]:
                return
            # If click on current origin endpoint, reset
            if (r,c) == paths[i][0]:
                reset_wire(i)
                return
            # If click on a cell in the wire, backtrack to that cell
            if (r,c) in paths[i]:
                idx = paths[i].index((r,c))
                while len(paths[i]) - 1 > idx:
                    rr,cc = paths[i].pop()
                    if (rr,cc) in visited:
                        del visited[(rr,cc)]
                    it = grid.item(rr,cc)
                    if it:
                        it.setBackground(QtGui.QColor('#0b0f13'))
                        it.setText('')

        grid.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        def on_click(row, col):
            rc = (row, col)
            # If click any endpoint, (re)start that wire from that endpoint
            for i,(a,b) in enumerate(coords):
                if rc == a or rc == b:
                    start_wire(i, origin=rc)
                    return
            if current is None:
                return
            if rc in paths[current]:
                backtrack_or_reset(current, row, col)
                return
            step_wire(current, row, col)
        def on_context(_pt):
            if current is None:
                return
            if paths[current] and len(paths[current]) > 1:
                rr,cc = paths[current].pop()
                if (rr,cc) in visited:
                    del visited[(rr,cc)]
                it = grid.item(rr,cc)
                if it:
                    it.setBackground(QtGui.QColor('#0b0f13'))
                    it.setText('')
        grid.cellClicked.connect(on_click)
        grid.customContextMenuRequested.connect(on_context)

        # Drag-to-draw support using an event filter on the viewport
        grid.setMouseTracking(True)
        class _DragFilter(QtCore.QObject):
            def __init__(self, parent=None):
                super().__init__(parent)
                self.pressed = False
            def eventFilter(self, obj, ev):
                nonlocal current
                if ev.type() == QtCore.QEvent.MouseButtonPress and ev.button() == QtCore.Qt.LeftButton:
                    self.pressed = True
                    idx = grid.indexAt(ev.pos())
                    if idx.isValid():
                        r,c = idx.row(), idx.column()
                        on_click(r,c)
                    return True
                if ev.type() == QtCore.QEvent.MouseMove and self.pressed:
                    idx = grid.indexAt(ev.pos())
                    if idx.isValid():
                        r,c = idx.row(), idx.column()
                        if current is not None:
                            if (r,c) in paths[current]:
                                backtrack_or_reset(current, r, c)
                            else:
                                step_wire(current, r, c)
                    return True
                if ev.type() == QtCore.QEvent.MouseButtonRelease and ev.button() == QtCore.Qt.LeftButton:
                    self.pressed = False
                    return True
                return False
        _df = _DragFilter(grid.viewport())
        grid.viewport().installEventFilter(_df)

        # Start with first wire default origin
        start_wire(0, origin=coords[0][0])

        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Cancel)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)
        if dlg.exec() == QtWidgets.QDialog.Accepted:
            reward = int(rng.bounded(2, 7))
            QtWidgets.QMessageBox.information(self, "Glitch Sealed", f"Recovered {reward} corrupt files.")
            try:
                self.info.add_event(f"Recovered {reward} corrupt files.")
            except Exception:
                pass
            return reward
        return 0

    def _vendor_dialog(self, engine: FoundationTerminal):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("SCP-404-V :: The Vendor")
        dlg.resize(880, 700)
        lay = QtWidgets.QVBoxLayout(dlg)
        # Animated ASCII cat using timer to alternate frames (use monospaced editor for stable layout)
        frame1 = (
            "⠀⠀⠀⢠⣾⣷⣦⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⠀⠀⣰⣿⣿⣿⣿⣷⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⠀⢰⣿⣿⣿⣿⣿⣿⣷⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⢀⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⣦⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⣤⣀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣶⣤⣄⣀⣀⣤⣤⣶⣾⣿⣿⣿⡷\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠁\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠁⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠏⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠏⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠏⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠏⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⡇⠀⡾⠻⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣧⡀⠁⣀⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡟⠉⢹⠉⠙⣿⣿⣿⣿⣿⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⣀⠀⣀⣼⣿⣿⣿⣿⡟⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠋⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠛⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠛⠀⠤⢀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⣿⣿⠿⣿⣿⣿⣿⣿⣿⣿⠿⠋⢃⠈⠢⡁⠒⠄⡀⠈⠁⠀⠀⠀⠀⠀⠀⠀\n"
            "⣿⣿⠟⠁⠀⠀⠈⠉⠉⠁⠀⠀⠀⠀⠈⠆⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
            "⠋⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠘⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀\n"
        )
        frame2 = frame1  # keep a single-frame art for now
        catBox = QtWidgets.QPlainTextEdit()
        catBox.setReadOnly(True)
        catBox.setMaximumHeight(220)
        catBox.setStyleSheet("QPlainTextEdit{background:#0b0f13;color:#cfead0;border:1px solid #28323e; font: 11pt 'Fira Code','JetBrains Mono','monospace';}")
        catBox.setPlainText(frame1)
        lay.addWidget(catBox)
        speak = QtWidgets.QLabel("It watches you from the corner.")
        speak.setStyleSheet("color:#ffd27f")
        lay.addWidget(speak)
        # subtle timer to keep consistent behavior (no animation change)
        t = QtCore.QTimer(dlg)
        t.setInterval(1200)
        t.timeout.connect(lambda: None)
        t.start()

        inv = QtWidgets.QLabel()
        def set_inv():
            inv.setText(f"Corrupt files: {engine.state.corrupt_files} | Threat: {engine.state.suspicion}% | Items: {', '.join(sorted(engine.state.items)) or '(none)'}")
        set_inv()
        inv.setStyleSheet("color:#9ab4c7")
        lay.addWidget(inv)

        # Lore box (progresses with clearance)
        loreBox = QtWidgets.QGroupBox("About SCP-404-V")
        loreLay = QtWidgets.QVBoxLayout(loreBox)
        lore = QtWidgets.QPlainTextEdit()
        lore.setReadOnly(True)
        lore.setStyleSheet("QPlainTextEdit{background:#0b0f13;color:#cfead0;border:1px solid #28323e; font: 10pt 'Fira Code';}")
        base_lore = (
            "Designation: 404-V\n"
            "A presence peering through glass. It barters in noise and knows your cursor by name.\n"
            "Return as your clearance grows."
        )
        l2_more = (
            "\n[Recovered Note — Level 2]\n"
            "There was a test; an accident; a process that should have scrubbed him.\n"
            "Instead, he compiled. He became a file. That's why he can see you."
        )
        lore.setPlainText(base_lore + (l2_more if engine.state.clearance >= 2 else ""))
        loreLay.addWidget(lore)
        lay.addWidget(loreBox)

        # Shop buttons
        btnRow = QtWidgets.QHBoxLayout()
        btnHint = QtWidgets.QPushButton("Buy Hint (3)")
        btnBreach = QtWidgets.QPushButton("Buy Br3achr (8)")
        btnPurge = QtWidgets.QPushButton("Purge Static (2)")
        btnGlitchKey = QtWidgets.QPushButton("Ask about Glitch (free)")
        btnRow.addWidget(btnHint); btnRow.addWidget(btnBreach); btnRow.addWidget(btnPurge); btnRow.addWidget(btnGlitchKey)
        lay.addLayout(btnRow)

        # Output box
        out = QtWidgets.QPlainTextEdit()
        out.setReadOnly(True)
        out.setStyleSheet("QPlainTextEdit{background:#0b0f13;color:#cfead0;border:1px solid #28323e;}")
        lay.addWidget(out, 1)

        def say(text):
            out.appendPlainText(text)

        def do_hint():
            if engine.state.corrupt_files < 3:
                say("[Vendor] Not enough fragments.")
                return
            name, ok = QtWidgets.QInputDialog.getText(dlg, "Hint", "File name:")
            if not ok or not name:
                return
            f = engine.repo.find_file_by_name(name)
            if not f or not f.get('puzzle'):
                say("[Vendor] That file holds no puzzle.")
                return
            from .puzzles import describe_puzzle
            engine.state.corrupt_files -= 3
            desc = describe_puzzle(f['puzzle'])
            say("[Hint] " + (desc.get('how') or 'No hint metadata.'))
            set_inv()

        def do_breach():
            if engine.state.corrupt_files < 8:
                say("[Vendor] You lack the noise.")
                return
            engine.state.corrupt_files -= 8
            engine.state.items.add('br3achr')
            say("[Vendor] Br3achr bound to your session. Use: breach <file>.")
            set_inv()

        def do_purge():
            if engine.state.corrupt_files < 2:
                say("[Vendor] Bring more shards.")
                return
            engine.state.corrupt_files -= 2
            engine._bump_suspion(-2)
            say("[Vendor] The static fades.")
            set_inv()

        def do_glitch_key():
            if 'glitch-key' in engine.state.items:
                say("[Vendor] You already have what you need: a token to touch the fracture.")
                return
            say("[Vendor] A glitch is a corrupted file the Foundation tried to purge. I want its shards for my own project. Help me, and I'll help you.")
            engine.state.items.add('glitch-key')
            say("[Vendor] Access token granted. File is 'glitch.dat'. Use: glitch or open glitch.dat")
            set_inv()

        btnHint.clicked.connect(do_hint)
        btnBreach.clicked.connect(do_breach)
        btnPurge.clicked.connect(do_purge)
        btnGlitchKey.clicked.connect(do_glitch_key)

        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        btns.rejected.connect(dlg.reject)
        lay.addWidget(btns)

        dlg.exec()


def main() -> int:
    """GUI entry point used by __main__.py"""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    win = MainWindow()
    win.show()
    return app.exec()
