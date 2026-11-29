"""Qt GUI — показывается, если установлен PySide6."""
import os
import csv
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QComboBox, QLineEdit, QTableWidget, QTableWidgetItem,
    QProgressBar, QLabel, QFileDialog, QHeaderView, QSpinBox,
)
from . import __version__, __author__
from .i18n import t
from .core import hash_many, HashResult

class Worker(QThread):
    progress = Signal(object)
    finished_all = Signal(list)

    def __init__(self, paths, algo, expected=None, workers=4):
        super().__init__()
        self.paths, self.algo, self.expected, self.workers = paths, algo, expected, workers

    def run(self):
        results = hash_many(self.paths, self.algo, workers=self.workers,
                            progress=lambda r: self.progress.emit(r),
                            expected_map=self.expected)
        self.finished_all.emit(results)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{t('app_title')} v{__version__} (Qt)")
        self.resize(1100, 700)
        self.paths = []
        self._build()

    def _build(self):
        root = QWidget()
        self.setCentralWidget(root)
        v = QVBoxLayout(root)

        top = QHBoxLayout()
        top.addWidget(QLabel(t("algo")))
        self.algo = QComboBox()
        self.algo.addItems(["md5", "sha1", "sha256", "sha512", "sha3_256", "blake2b", "blake2s"])
        top.addWidget(self.algo)
        top.addWidget(QLabel(t("threads")))
        self.workers = QSpinBox()
        self.workers.setRange(1, 32)
        self.workers.setValue(4)
        top.addWidget(self.workers)
        top.addWidget(QPushButton(t("add_files"), clicked=self.add_files))
        top.addWidget(QPushButton(t("add_folder"), clicked=self.add_folder))
        top.addWidget(QPushButton(t("clear"), clicked=self.clear))
        top.addWidget(QLabel(t("expected")))
        self.expected = QLineEdit()
        self.expected.setMinimumWidth(300)
        top.addWidget(self.expected, 1)
        v.addLayout(top)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels([
            t("file"), t("size"), t("algo"), t("hash"), t("status"), t("time")
        ])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        v.addWidget(self.table, 1)

        self.progress = QProgressBar()
        v.addWidget(self.progress)
        btns = QHBoxLayout()
        btns.addWidget(QPushButton(t("run"), clicked=self.start))
        btns.addWidget(QPushButton(t("export_csv"), clicked=self.export))
        v.addLayout(btns)
        self.status = QLabel(f"{t('ready')} v{__version__} by {__author__}")
        v.addWidget(self.status)

    def add_files(self):
        for p in QFileDialog.getOpenFileNames(self, t("add_files"))[0]:
            if p not in self.paths:
                self.paths.append(p)
        self._refill()

    def add_folder(self):
        d = QFileDialog.getExistingDirectory(self, t("add_folder"))
        if d:
            for root, _, names in os.walk(d):
                for n in names:
                    p = os.path.join(root, n)
                    if p not in self.paths:
                        self.paths.append(p)
            self._refill()

    def clear(self):
        self.paths.clear()
        self._refill()

    def _refill(self):
        self.table.setRowCount(0)
        for p in self.paths:
            try:
                size = os.path.getsize(p)
            except OSError:
                size = -1
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(p))
            self.table.setItem(row, 1, QTableWidgetItem(str(size)))
            self.table.setItem(row, 5, QTableWidgetItem("—"))

    def start(self):
        if not self.paths:
            return
        exp = self.expected.text().strip().lower()
        expected_map = {p: exp for p in self.paths} if exp else None
        self.worker = Worker(list(self.paths), self.algo.currentText(),
                            expected_map, workers=os.cpu_count() or 4)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_all.connect(self._on_done)
        self.progress.setValue(0)
        self.worker.start()

    def _on_progress(self, r: HashResult):
        for i in range(self.table.rowCount()):
            if self.table.item(i, 0).text() == r.path:
                self.table.setItem(i, 2, QTableWidgetItem(r.algo))
                self.table.setItem(i, 3, QTableWidgetItem(r.digest))
                self.table.setItem(i, 4, QTableWidgetItem(r.status))
                self.table.setItem(i, 5, QTableWidgetItem(f"{r.elapsed:.2f} s"))
                color = {"OK": "#39c26a", "MISMATCH": "#e5534b", "ERROR": "#d29922"}.get(r.status)
                if color:
                    for c in (4, 3):
                        self.table.item(i, c).setForeground(QColor(color))
                break

    def _on_done(self, results):
        ok = sum(1 for r in results if r.status == "OK")
        bad = sum(1 for r in results if r.status == "MISMATCH")
        err = sum(1 for r in results if r.status == "ERROR")
        self.progress.setValue(100)
        self.status.setText(f"{t('done')} {t('ok_count')}: {ok} | {t('mismatch_count')}: {bad} | {t('error_count')}: {err}")

    def export(self):
        p, _ = QFileDialog.getSaveFileName(self, t("export_csv"), filter="CSV (*.csv)")
        if not p:
            return
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "algo", "hash", "status"])
            for r in range(self.table.rowCount()):
                w.writerow([
                    self.table.item(r, c).text() if self.table.item(r, c) else ""
                    for c in (0, 2, 3, 4)
                ])
        self.status.setText(f"{t('exported')} {p}")

def run():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    app.exec()