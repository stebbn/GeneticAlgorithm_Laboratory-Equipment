import csv
import io
import tkinter as tk
from dataclasses import astuple, fields
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from modules.config import CAPACITIES, LAB_MINUTES
from modules.dataset import generate_requests
from modules.models import Lab, Request

COLUMNS = [field.name for field in fields(Request)]


def request_csv(requests):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(astuple(request) for request in requests)
    return stream.getvalue()


def parse_requests(contents):
    reader = csv.DictReader(io.StringIO(contents))
    if reader.fieldnames != COLUMNS:
        raise ValueError("Expected CSV header: " + ", ".join(COLUMNS))
    requests = []
    ids = set()
    for row in reader:
        for key, convert in Request.__annotations__.items():
            try:
                value = convert(row[key].strip())
                if key in ("id", "submission_order", "duration") and value < 1:
                    raise ValueError("must be positive")
                if key == "deadline" and value < 0:
                    raise ValueError("must be nonnegative")
                if key == "equipment" and not value:
                    raise ValueError("equipment is required")
                if key == "urgency" and not 1 <= value <= 5:
                    raise ValueError("use 1 through 5")
                if key.endswith("probability") and not 0 <= value <= 1:
                    raise ValueError("use 0 through 1")
                if key == "id" and value in ids:
                    raise ValueError("duplicate request ID")
                row[key] = value
            except (ValueError, AttributeError) as error:
                raise ValueError(f"Row {reader.line_num}, {key}: {error}") from error
        if None in row:
            raise ValueError(f"Row {reader.line_num}: extra CSV field")
        requests.append(Request(**row))
        ids.add(row["id"])
    if not requests:
        raise ValueError("Enter at least one reservation.")
    return tuple(requests)


class DataTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.values = {}
        for i, (name, value) in enumerate(
            dict(
                Minutes=LAB_MINUTES, **CAPACITIES["limited"], Seed=171, Requests=20
            ).items()
        ):
            ttk.Label(bar, text=name).grid(row=0, column=i, sticky="w", padx=3)
            var = tk.StringVar(value=str(value))
            ttk.Entry(bar, textvariable=var, width=12).grid(row=1, column=i, padx=3)
            self.values[name] = var
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=8)
        for name, action in [
            ("Generate", self.generate),
            ("Open CSV", self.load),
            ("Save CSV", self.save),
            ("Add row", self.add),
            ("Remove row", self.remove),
        ]:
            ttk.Button(
                actions, text=name, command=lambda fn=action: self.guard(fn)
            ).pack(side="left", padx=2)
        ttk.Label(
            self,
            text="Edit reservation values directly below. Select a line to remove its request.",
        ).pack(anchor="w")
        from tkinter.scrolledtext import ScrolledText

        self.editor = ScrolledText(self, wrap="none", undo=True)
        self.editor.pack(fill="both", expand=True)
        self.generate()

    def guard(self, action):
        try:
            action()
        except (ValueError, OSError, csv.Error) as error:
            messagebox.showerror("Reservation data", str(error), parent=self)

    def number(self, name, minimum):
        try:
            value = int(self.values[name].get())
            if value < minimum:
                raise ValueError()
            return value
        except ValueError:
            raise ValueError(
                f"{name} must be an integer of at least {minimum}."
            ) from None

    def snapshot(self):
        counts = {kind: self.number(kind, 0) for kind in CAPACITIES["limited"]}
        return parse_requests(self.editor.get("1.0", "end-1c")), Lab.from_counts(
            counts, self.number("Minutes", 1)
        )

    def display(self, contents):
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", contents.rstrip("\n"))

    def generate(self):
        requests = generate_requests(
            self.number("Requests", 1),
            tuple(CAPACITIES["limited"]),
            self.number("Seed", 0),
        )
        self.display(request_csv(requests))

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if path:
            self.display(
                request_csv(parse_requests(Path(path).read_text(encoding="utf-8-sig")))
            )

    def save(self):
        contents = request_csv(parse_requests(self.editor.get("1.0", "end-1c")))
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )
        if path:
            Path(path).write_text(contents, encoding="utf-8")

    def add(self):
        text = self.editor.get("1.0", "end-1c").rstrip()
        requests = parse_requests(text) if len(text.splitlines()) > 1 else ()
        next_id = max((r.id for r in requests), default=0) + 1
        order = max((r.submission_order for r in requests), default=0) + 1
        self.editor.insert("end-1c", f"\n{next_id},{order},Printer,30,480,1,1,0")
        self.editor.see("end")

    def remove(self):
        line = int(self.editor.index("insert").split(".")[0])
        if line > 1:
            self.editor.delete(f"{line}.0", f"{line + 1}.0")
