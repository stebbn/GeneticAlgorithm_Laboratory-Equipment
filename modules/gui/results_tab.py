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
        self.graph = ttk.Label(self, anchor="center")
        self.graph_overview = ttk.Frame(self)
        self.graph_overview.pack(fill="x")
        self.overview_run = None
        self.result_table = Table(self)

    def show_graph_overview(self):
        from PIL import Image, ImageTk

        if self.overview_run != self.workspace.result:
            for widget in self.graph_overview.winfo_children():
                widget.destroy()
            for name in ("waiting_time.png", "service_outcomes.png"):
                path = self.workspace.result / name
                if not path.is_file():
                    continue
                with Image.open(path) as source:
                    source.thumbnail(
                        (
                            min(
                                520,
                                max(220, self.workspace.root.winfo_width() // 2 - 32),
                            ),
                            260,
                        ),
                        Image.Resampling.LANCZOS,
                    )
                    image = ImageTk.PhotoImage(source)
                button = ttk.Button(
                    self.graph_overview,
                    image=image,
                    command=lambda filename=name: self.select_result(filename),
                )
                button.image = image
                button.pack(side="left", expand=True)
            self.overview_run = self.workspace.result
        self.graph_overview.pack(fill="x", before=self.result_table)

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
                from PIL import Image, ImageTk

                with Image.open(self.workspace.result / self.file.get()) as source:
                    preview = source.copy()
                preview.thumbnail(
                    (
                        max(400, self.workspace.root.winfo_width() - 60),
                        max(300, self.workspace.root.winfo_height() - 140),
                    ),
                    Image.Resampling.LANCZOS,
                )
                self.preview_image = ImageTk.PhotoImage(preview)
                self.graph.configure(image=self.preview_image)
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
