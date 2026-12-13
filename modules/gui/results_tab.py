import csv
import json
import re
import shutil
import tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import filedialog, messagebox, ttk
from uuid import uuid4

from modules.experiments.exports import load_json
from modules.experiments.sessions import snapshot
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab

from .table import Table


def destination(root, name):
    if (
        not name
        or name in (".", "..")
        or name.endswith((" ", "."))
        or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
        or name.split(".")[0].upper()
        in {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"{prefix}{i}" for prefix in ("COM", "LPT") for i in range(1, 10)),
        }
    ):
        raise ValueError("Use a valid single folder name.")
    target = root / name
    index = 2
    while target.exists() or target.is_symlink():
        target = root / f"{name}-{index}"
        index += 1
    return target


def export_run(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=target.parent) as temp:
        staged = Path(temp) / "run"
        shutil.copytree(source, staged)
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        staged.rename(target)


class ChartPreview(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, width=1, height=1, highlightthickness=0, bg="white")
        self.picture = self.create_image(0, 0)
        self.source = None
        self.pending = None
        self.bind("<Configure>", self.schedule_resize)
        self.bind("<Destroy>", self.cancel_resize)

    def load(self, path):
        from PIL import Image

        with Image.open(path) as source:
            self.source = source.copy()
        self.schedule_resize()

    def cancel_resize(self, event=None):
        if self.pending is not None:
            self.after_cancel(self.pending)
            self.pending = None

    def schedule_resize(self, event=None):
        self.cancel_resize()
        self.pending = self.after(70, self.resize)

    def resize(self):
        from PIL import Image, ImageOps, ImageTk

        self.pending = None
        width, height = self.winfo_width(), self.winfo_height()
        if self.source is None or min(width, height) <= 1:
            return
        fitted = ImageOps.contain(
            self.source, (width, height), Image.Resampling.LANCZOS
        )
        self.image = ImageTk.PhotoImage(fitted, master=self)
        self.coords(self.picture, width / 2, height / 2)
        self.itemconfigure(self.picture, image=self.image)


class ResultsTab(ttk.Frame):
    def __init__(self, parent, workspace):
        super().__init__(parent, padding=8)
        self.workspace = workspace
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.file = tk.StringVar(value="policy_metrics.csv")
        choices = (
            "policy_metrics.csv",
            "paired_differences.csv",
            "requests.csv",
            "service_outcomes.csv",
        )
        self.picker = picker = ttk.Combobox(
            bar, values=choices, textvariable=self.file, state="readonly"
        )
        picker.pack(side="left")
        picker.bind("<<ComboboxSelected>>", lambda _: self.show_results())
        for title, action in (
            ("Open run…", self.open_run),
            ("Replay run", self.replay_run),
            ("Export run…", self.export_results),
        ):
            ttk.Button(bar, text=title, command=action).pack(side="left")
        self.graph = ChartPreview(self)
        self.graph_overview = ttk.Frame(self)
        self.graph_overview.pack_propagate(False)
        self.bind("<Configure>", self.resize_overview)
        self.overview_run = None
        self.result_table = Table(self)

    def resize_overview(self, event):
        self.graph_overview.configure(height=max(1, int(event.height * 0.42)))

    def show_graph_overview(self):
        if self.overview_run != self.workspace.result:
            for widget in self.graph_overview.winfo_children():
                widget.destroy()
            for name in ("waiting_time.png", "service_outcomes.png"):
                path = self.workspace.result / name
                if not path.is_file():
                    continue
                preview = ChartPreview(self.graph_overview)
                preview.configure(cursor="hand2", takefocus=True)
                for trigger in ("<Button-1>", "<Return>", "<space>"):
                    preview.bind(
                        trigger,
                        lambda event, filename=name: self.select_result(filename),
                    )
                preview.pack(side="left", fill="both", expand=True, padx=3)
                preview.load(path)
            self.overview_run = self.workspace.result
        if self.graph_overview.winfo_children():
            self.graph_overview.pack(fill="x", before=self.result_table)
        else:
            self.graph_overview.pack_forget()

    def select_result(self, filename):
        self.file.set(filename)
        self.show_results()

    def show_results(self):
        if self.workspace.result:
            files = sorted(
                p.name
                for p in self.workspace.result.iterdir()
                if p.suffix in (".csv", ".png")
            )
            self.picker.configure(values=files)
            if self.file.get().endswith(".png"):
                self.graph.load(self.workspace.result / self.file.get())
                self.graph_overview.pack_forget()
                self.result_table.pack_forget()
                self.graph.pack(fill="both", expand=True)
                return
            self.graph.pack_forget()
            self.result_table.pack(fill="both", expand=True)
            self.show_graph_overview()
            with (self.workspace.result / self.file.get()).open(
                encoding="utf-8-sig", newline=""
            ) as stream:
                reader = csv.DictReader(stream)
                self.result_table.show(reader.fieldnames, reader)

    def open_run(self):
        path = filedialog.askdirectory(initialdir=self.workspace.storage / "runs")
        if not path:
            return
        folder = Path(path)
        if not (folder / "policy_metrics.csv").is_file():
            # Import earlier rolling JSON runs using the archived per-request truth.
            if (folder / "arrivals.json").is_file():
                from modules.config import GAConfig
                from modules.scheduling.rolling import Arrival

                def legacy():
                    cfg = json.loads(load_json(folder / "configuration.json"))
                    trace = [
                        (Arrival(**a["request"]), a["actual_minutes"])
                        for a in json.loads(load_json(folder / "arrivals.json"))
                    ]
                    lab = Lab.from_counts(
                        cfg["machines"], cfg["closing"] - cfg["opening"]
                    )
                    day = LiveDay(
                        lab,
                        cfg["opening"],
                        cfg["seed"],
                        "GA",
                        GAConfig(**cfg["ga"]),
                        trace,
                    )
                    day.advance(day.closing)
                    return [snapshot(day, uuid4().hex, len(trace))]

                self.workspace.submit(legacy)
            else:
                messagebox.showerror(
                    "Open run", "Choose a rolling research run directory."
                )
            return
        self.workspace.result = folder
        self.file.set(
            "comparison.csv"
            if (self.workspace.result / "comparison.csv").exists()
            else "policy_metrics.csv"
        )
        self.show_results()

    def replay_run(self):
        if self.workspace.result:
            paths = sorted(self.workspace.result.glob("*/session.json"))
            if paths:
                self.workspace.submit(
                    lambda: (json.loads(load_json(p)) for p in paths), days=len(paths)
                )

    def export_results(self):
        if self.workspace.result:
            parent = filedialog.askdirectory()
            if parent:
                if (
                    Path(parent)
                    .resolve()
                    .is_relative_to(self.workspace.result.resolve())
                ):
                    messagebox.showerror("Export", "Choose a folder outside this run.")
                    return
                export_run(
                    self.workspace.result,
                    destination(Path(parent), self.workspace.result.name),
                )
