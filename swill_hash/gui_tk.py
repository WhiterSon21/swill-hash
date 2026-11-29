"""Tkinter GUI — fallback, если PySide6 не установлен."""
from __future__ import annotations
import os
import csv
import time
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from . import __version__, __author__
from .i18n import t, set_lang, get_lang
from .core import hash_file, HashResult, write_sums_file, HAS_FILE_DIGEST

ALGOS = ["md5", "sha1", "sha224", "sha256", "sha384", "sha512",
         "sha3_256", "sha3_512", "blake2b", "blake2s"]

def _fmt_size(n: int) -> str:
    if n is None or n < 0:
        return "?"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{t('app_title')} v{__version__} — {__author__}")
        self.geometry("1150x700")
        self.minsize(900, 560)

        self.paths: list[str] = []
        self.results: dict[str, HashResult] = {}
        self.worker: threading.Thread | None = None
        self.stop_flag = False
        self.pause_flag = False
        self._theme_dark = True

        self._apply_theme()
        self._build()
        self._bind_keys()

    def _apply_theme(self):
        bg, fg = ("#1e1f22", "#e6e6e6") if self._theme_dark else ("#f4f5f7", "#1f2328")
        entry_bg = "#2b2d31" if self._theme_dark else "#ffffff"
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=bg, foreground=fg, fieldbackground=entry_bg)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Treeview", background=entry_bg, fieldbackground=entry_bg,
                        foreground=fg, rowheight=24)
        style.configure("Treeview.Heading", font=(None, 10, "bold"))
        self.configure(bg=bg)

    def _toggle_theme(self):
        self._theme_dark = not self._theme_dark
        self._apply_theme()

    def _build(self):
        # Очищаем окно перед перерисовкой (для смены языка)
        for widget in self.winfo_children():
            widget.destroy()

        top = ttk.Frame(self, padding=8)
        top.pack(fill="x")

        ttk.Label(top, text=t("algo")).pack(side="left")
        self.algo_var = tk.StringVar(value="sha256")
        ttk.Combobox(top, textvariable=self.algo_var, values=ALGOS,
                     state="readonly", width=12).pack(side="left", padx=(4, 12))

        ttk.Button(top, text=t("add_files"), command=self.add_files).pack(side="left", padx=2)
        ttk.Button(top, text=t("add_folder"), command=self.add_folder).pack(side="left", padx=2)
        ttk.Button(top, text=t("clear"), command=self.clear).pack(side="left", padx=2)
        ttk.Button(top, text=t("theme"), command=self._toggle_theme).pack(side="left", padx=2)

        ttk.Label(top, text=t("expected")).pack(side="left", padx=(12, 4))
        self.expected_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.expected_var, width=42).pack(side="left")

        # --- Переключатель языка ---
        ttk.Label(top, text=t("lang_btn")).pack(side="right", padx=(12, 4))
        self.lang_var = tk.StringVar(value=get_lang().upper())
        lang_cb = ttk.Combobox(top, textvariable=self.lang_var, values=["EN", "RU"], state="readonly", width=5)
        lang_cb.pack(side="right")
        lang_cb.bind("<<ComboboxSelected>>", self._change_lang)

        fbar = ttk.Frame(self, padding=(8, 0))
        fbar.pack(fill="x")
        ttk.Label(fbar, text=t("search")).pack(side="left")
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ttk.Entry(fbar, textvariable=self.search_var, width=30).pack(side="left", padx=4)
        ttk.Label(fbar, text=t("status")).pack(side="left", padx=(12, 2))
        self.filter_var = tk.StringVar(value=t("all"))
        cb = ttk.Combobox(fbar, textvariable=self.filter_var,
                          values=[t("all"), "OK", "MISMATCH", "ERROR", "—"],
                          state="readonly", width=12)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.refresh())

        mid = ttk.Frame(self, padding=8)
        mid.pack(fill="both", expand=True)
        cols = ("file", "size", "algo", "hash", "status", "time", "speed")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="extended")
        for c, (t_key, w, a) in {
            "file": ("file", 300, "w"),
            "size": ("size", 90, "e"),
            "algo": ("algo", 90, "center"),
            "hash": ("hash", 380, "w"),
            "status": ("status", 100, "center"),
            "time": ("time", 80, "center"),
            "speed": ("speed", 90, "center"),
        }.items():
            self.tree.heading(c, text=t(t_key), command=lambda col=c: self.sort_by(col))
            self.tree.column(c, width=w, anchor=a)
        self.tree.tag_configure("ok", foreground="#39c26a")
        self.tree.tag_configure("mismatch", foreground="#e5534b")
        self.tree.tag_configure("error", foreground="#d29922")
        vsb = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(mid, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        mid.rowconfigure(0, weight=1)
        mid.columnconfigure(0, weight=1)

        self.tree.bind("<Button-3>", self._ctx_menu)
        self.tree.bind("<Double-1>", lambda e: self.copy_hash())

        btm = ttk.Frame(self, padding=8)
        btm.pack(fill="x")
        self.progress = ttk.Progressbar(btm, mode="determinate")
        self.progress.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ttk.Button(btm, text=t("run"), command=self.start).pack(side="left", padx=2)
        ttk.Button(btm, text=t("pause"), command=self.toggle_pause).pack(side="left", padx=2)
        ttk.Button(btm, text=t("stop"), command=self.stop).pack(side="left", padx=2)
        ttk.Button(btm, text=t("export_csv"), command=self.export_csv).pack(side="left", padx=2)
        ttk.Button(btm, text=t("export_sums"), command=self.export_sums).pack(side="left", padx=2)

        self.status_var = tk.StringVar(
            value=f"{t('ready')} v{__version__} by {__author__} | file_digest: {'yes' if HAS_FILE_DIGEST else 'no'}")
        ttk.Label(self, textvariable=self.status_var, anchor="w",
                  padding=(10, 4)).pack(fill="x")
        
        # Применяем тему и восстанавливаем список файлов после перерисовки
        self._apply_theme()
        self.refresh()

    def _change_lang(self, event=None):
        """Вызывается при смене языка в выпадающем списке."""
        new_lang = self.lang_var.get().lower()
        set_lang(new_lang)
        # Перерисовываем интерфейс
        self.title(f"{t('app_title')} v{__version__} — {__author__}")
        self._build()

    def _bind_keys(self):
        self.bind("<Control-o>", lambda e: self.add_files())
        self.bind("<Control-l>", lambda e: self.clear())
        self.bind("<F5>", lambda e: self.start())
        self.bind("<F6>", lambda e: self.toggle_pause())
        self.bind("<F7>", lambda e: self.stop())
        self.bind("<Control-c>", lambda e: self.copy_hash())
        self.bind("<Delete>", lambda e: self.remove_selected())

    def add_files(self):
        for p in filedialog.askopenfilenames(title=t("add_files")):
            if p not in self.paths:
                self.paths.append(p)
        self.refresh()

    def add_folder(self):
        d = filedialog.askdirectory(title=t("add_folder"))
        if not d:
            return
        for root, _, names in os.walk(d):
            for n in names:
                p = os.path.join(root, n)
                if p not in self.paths:
                    self.paths.append(p)
        self.refresh()

    def clear(self):
        self.paths.clear()
        self.results.clear()
        self.refresh()
        if hasattr(self, 'progress'):
            self.progress["value"] = 0

    def remove_selected(self):
        sel = set(self.tree.selection())
        if not sel:
            return
        idxs = sorted(self.tree.index(i) for i in sel)
        visible = [p for p in self.paths if self._visible(p)]
        to_remove = {visible[i] for i in idxs if 0 <= i < len(visible)}
        self.paths = [p for p in self.paths if p not in to_remove]
        self.refresh()

    def _visible(self, p: str) -> bool:
        needle = self.search_var.get().lower().strip()
        if needle and needle not in p.lower():
            return False
        f = self.filter_var.get()
        if f != t("all"):
            r = self.results.get(p)
            if not r or r.status != f:
                return False
        return True

    def refresh(self):
        self.tree.delete(*self.tree.get_children())
        for p in self.paths:
            if not self._visible(p):
                continue
            r = self.results.get(p)
            try:
                size = _fmt_size(os.path.getsize(p))
            except OSError:
                size = "?"
            if r:
                tag = {"OK": "ok", "MISMATCH": "mismatch", "ERROR": "error"}.get(r.status, "")
                vals = (p, size, r.algo, r.digest, r.status,
                        f"{r.elapsed:.2f} s" if r.elapsed else "",
                        f"{r.speed_bps / 1024 / 1024:.1f} MB/s" if r.speed_bps else "")
            else:
                tag, vals = "", (p, size, "", "", "—", "", "")
            self.tree.insert("", "end", values=vals, tags=(tag,) if tag else ())

    def sort_by(self, col):
        rev = getattr(self, f"_rev_{col}", False)
        key = {
            "file": lambda p: p.lower(),
            "size": lambda p: os.path.getsize(p) if os.path.exists(p) else -1,
            "algo": lambda p: (self.results.get(p).algo if self.results.get(p) else ""),
            "hash": lambda p: (self.results.get(p).digest if self.results.get(p) else ""),
            "status": lambda p: (self.results.get(p).status if self.results.get(p) else ""),
            "time": lambda p: (self.results.get(p).elapsed if self.results.get(p) else 0),
            "speed": lambda p: (self.results.get(p).speed_bps if self.results.get(p) else 0),
        }[col]
        self.paths.sort(key=key, reverse=rev)
        setattr(self, f"_rev_{col}", not rev)
        self.refresh()

    def start(self):
        if not self.paths:
            return
        if self.worker and self.worker.is_alive():
            return
        self.stop_flag = False
        self.pause_flag = False
        self.results.clear()
        self.refresh()
        self.progress["value"] = 0
        algo = self.algo_var.get()
        exp = self.expected_var.get().strip().lower()
        expected_map = {p: exp for p in self.paths} if exp else None
        self.worker = threading.Thread(
            target=self._run, args=(list(self.paths), algo, expected_map), daemon=True)
        self.worker.start()

    def _run(self, paths, algo, expected_map):
        total = len(paths)
        done = 0
        for p in paths:
            if self.stop_flag:
                break
            while self.pause_flag and not self.stop_flag:
                time.sleep(0.1)
            r = hash_file(p, algo)
            if expected_map and p in expected_map and r.status == "OK":
                r.expected = expected_map[p]
                r.status = "OK" if r.digest.lower() == r.expected else "MISMATCH"
            self.results[p] = r
            done += 1
            self.after(0, self.refresh)
            self.after(0, self._set_progress, done / total * 100)
        self.after(0, self._done)

    def _set_progress(self, v):
        self.progress["value"] = max(0, min(100, v))

    def _done(self):
        ok = sum(1 for r in self.results.values() if r.status == "OK")
        bad = sum(1 for r in self.results.values() if r.status == "MISMATCH")
        err = sum(1 for r in self.results.values() if r.status == "ERROR")
        self.status_var.set(f"{t('done')} {t('ok_count')}: {ok} | {t('mismatch_count')}: {bad} | {t('error_count')}: {err}")

    def toggle_pause(self):
        if self.worker and self.worker.is_alive():
            self.pause_flag = not self.pause_flag
            self.status_var.set(t("paused") if self.pause_flag else t("resumed"))

    def stop(self):
        self.stop_flag = True

    def _ctx_menu(self, event):
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        self.tree.selection_set(iid)
        m = tk.Menu(self, tearoff=0)
        m.add_command(label=t("copy_hash"), command=self.copy_hash)
        m.add_command(label=t("copy_path"), command=self.copy_path)
        m.add_separator()
        m.add_command(label=t("remove"), command=self.remove_selected)
        m.post(event.x_root, event.y_root)

    def _sel_path(self):
        sel = self.tree.selection()
        if not sel:
            return None
        i = self.tree.index(sel[0])
        vis = [p for p in self.paths if self._visible(p)]
        return vis[i] if 0 <= i < len(vis) else None

    def _clip(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)
        self.status_var.set(t("copied"))

    def copy_hash(self):
        p = self._sel_path()
        r = self.results.get(p) if p else None
        if r and r.digest:
            self._clip(r.digest)

    def copy_path(self):
        p = self._sel_path()
        if p:
            self._clip(p)

    def export_csv(self):
        if not self.results:
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["file", "algo", "hash", "status", "time", "speed_bps"])
            for p, r in self.results.items():
                w.writerow([p, r.algo, r.digest, r.status, f"{r.elapsed:.4f}", f"{r.speed_bps:.1f}"])
        self.status_var.set(f"{t('exported')} {path}")

    def export_sums(self):
        if not self.results:
            return
        path = filedialog.asksaveasfilename(defaultextension=".sha256")
        if not path:
            return
        write_sums_file(path, self.results.values())
        self.status_var.set(f"{t('sums_saved')} {path}")

def run():
    App().mainloop()

if __name__ == "__main__":
    run()