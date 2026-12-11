import csv
import re
import shutil
import tkinter as tk
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import messagebox, simpledialog, ttk

from modules.config import RESULTS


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
    def __init__(self, parent):
        super().__init__(parent, padding=8)
        self.source = None
        self.paths = {}
        self.name = tk.StringVar()
        controls = ttk.Frame(self)
        controls.pack(fill="x")
        self.selector = ttk.Combobox(
            controls, state="readonly", textvariable=self.name, width=54
        )
        self.selector.pack(side="left")
        self.selector.bind("<<ComboboxSelected>>", lambda event: self.show())
        self.button = ttk.Button(
            controls, text="Export results", command=self.export, state="disabled"
        )
        self.button.pack(side="right")
        self.panel = ttk.Frame(self)
        self.panel.pack(fill="both", expand=True, pady=8)

    def load(self, directory):
        self.source = directory
        self.paths = {}
        for path in sorted(directory.rglob("*")):
            if path.suffix not in (".png", ".csv", ".txt"):
                continue
            label = path.relative_to(directory).as_posix()
            if (
                path.parent == directory
                and path.suffix == ".csv"
                and (
                    path.stem.endswith(("_timetable", "_unscheduled"))
                    or path.stem in ("demo_requests", "ga_fitness")
                )
            ):
                continue
            if path.parent == directory and path.suffix == ".png":
                if path.stem in ("ga_gantt", "fcfs_gantt", "ga_fitness"):
                    label = "Trial 000 / " + label
            self.paths[label] = path
        self.selector.configure(values=list(self.paths))
        self.name.set(
            "comparison_mean.csv"
            if "comparison_mean.csv" in self.paths
            else "test_results.csv"
        )
        self.button.configure(state="normal")
        self.show()

    def show(self):
        for child in self.panel.winfo_children():
            child.destroy()
        path = self.paths[self.name.get()]
        if path.suffix == ".png":
            from PIL import Image, ImageTk

            with Image.open(path) as img:
                img.thumbnail(
                    (
                        max(self.winfo_width() - 40, 700),
                        max(self.winfo_height() - 80, 400),
                    )
                )
                self.image = ImageTk.PhotoImage(img)
            ttk.Label(self.panel, image=self.image).pack()
            return
        if path.suffix == ".txt":
            from tkinter.scrolledtext import ScrolledText

            box = ScrolledText(self.panel)
            box.pack(fill="both", expand=True)
            box.insert("1.0", path.read_text(encoding="utf-8"))
            box.configure(state="disabled")
            return
        with path.open(encoding="utf-8", newline="") as stream:
            reader = csv.reader(stream)
            columns = next(reader)
            grid = ttk.Treeview(self.panel, columns=columns, show="headings")
            for key in columns:
                grid.heading(key, text=key)
                grid.column(key, width=max(100, len(key) * 8))
            for row in reader:
                grid.insert("", "end", values=row)
        for orient, side, fill in (
            ("horizontal", "bottom", "x"),
            ("vertical", "right", "y"),
        ):
            axis = fill
            scroll = ttk.Scrollbar(
                self.panel, orient=orient, command=getattr(grid, axis + "view")
            )
            grid.configure(**{axis + "scrollcommand": scroll.set})
            scroll.pack(side=side, fill=fill)
        grid.pack(fill="both", expand=True)

    def export(self):
        name = simpledialog.askstring(
            "Export results", "Folder name under results/", parent=self
        )
        if name is None:
            return
        try:
            target = destination(RESULTS, name)
            if messagebox.askokcancel(
                "Export results", f"Save this run to\n{target}?", parent=self
            ):
                export_run(self.source, target)
                messagebox.showinfo("Export complete", str(target), parent=self)
        except (ValueError, OSError) as error:
            messagebox.showerror("Export results", str(error), parent=self)
