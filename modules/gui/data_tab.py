import csv
import io
import tkinter as tk
from dataclasses import astuple, fields
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from modules.config import CAPACITIES, LAB_MINUTES
from modules.experiments.dataset import generate_requests
from modules.scheduling.models import Lab, Request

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
        ]:
            ttk.Button(
                actions, text=name, command=lambda fn=action: self.guard(fn)
            ).pack(side="left", padx=2)

        footer = ttk.Frame(self)
        footer.pack(side="bottom", fill="x", pady=(8, 0))
        ttk.Button(footer, text="+ Add row", command=lambda: self.guard(self.add)).pack(
            side="left"
        )

        table = ttk.Frame(self, relief="solid", borderwidth=1)
        table.pack(fill="both", expand=True)
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(table, highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")

        vertical = ttk.Scrollbar(table, orient="vertical", command=self.canvas.yview)
        vertical.grid(row=0, column=1, sticky="ns")

        horizontal = ttk.Scrollbar(
            table, orient="horizontal", command=self.canvas.xview
        )
        horizontal.grid(row=1, column=0, sticky="ew")

        self.canvas.configure(
            yscrollcommand=vertical.set, xscrollcommand=horizontal.set
        )

        self.grid_frame = ttk.Frame(self.canvas, padding=5)
        self.table_window = self.canvas.create_window(
            0, 0, anchor="nw", window=self.grid_frame
        )
        self.grid_frame.bind("<Configure>", self.resize_table)
        self.canvas.bind("<Configure>", self.resize_table)
        self.canvas.bind("<MouseWheel>", self.scroll_table)
        self.grid_frame.bind("<MouseWheel>", self.scroll_table)
        self.rows = {}
        self.next_row = 1

        headings = (
            "ID",
            "Order",
            "Equipment",
            "Duration (min)",
            "Deadline (min)",
            "Urgency",
            "Show-up chance",
            "Overrun chance",
            "Delete",
        )
        for col, title in enumerate(headings):
            heading = ttk.Label(
                self.grid_frame, text=title, padding=(4, 6), anchor="center"
            )
            heading.grid(row=0, column=col, sticky="ew")
            heading.bind("<MouseWheel>", self.scroll_table)
            if col < len(COLUMNS):
                self.grid_frame.columnconfigure(col, weight=1)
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

    def resize_table(self, event=None):
        width = max(self.canvas.winfo_width(), self.grid_frame.winfo_reqwidth())
        self.canvas.itemconfigure(self.table_window, width=width)
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def scroll_table(self, event):
        self.canvas.yview_scroll(-int(event.delta / 120), "units")
        return "break"

    def requests(self):
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        for entries, _ in self.rows.values():
            writer.writerow(entry.get() for entry in entries)

        return parse_requests(stream.getvalue())

    def snapshot(self):
        counts = {kind: self.number(kind, 0) for kind in CAPACITIES["limited"]}

        return self.requests(), Lab.from_counts(counts, self.number("Minutes", 1))

    def display(self, requests):
        for row in list(self.rows):
            self.remove(row)
        self.next_row = 1

        for request in requests:
            self.insert_row(astuple(request))
        self.canvas.yview_moveto(0)

    def generate(self):
        requests = generate_requests(
            self.number("Requests", 1),
            tuple(CAPACITIES["limited"]),
            self.number("Seed", 0),
        )
        self.display(requests)

    def load(self):
        path = filedialog.askopenfilename(filetypes=[("CSV", "*.csv")])
        if path:
            self.display(parse_requests(Path(path).read_text(encoding="utf-8-sig")))

    def save(self):
        contents = request_csv(self.requests())
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV", "*.csv")]
        )

        if path:
            Path(path).write_text(contents, encoding="utf-8")

    def insert_row(self, values):
        row = self.next_row
        self.next_row += 1
        entries = []
        widths = (5, 6, 15, 10, 10, 7, 13, 13)

        for col, (value, width) in enumerate(zip(values, widths)):
            entry = ttk.Entry(self.grid_frame, width=width)
            entry.insert(0, str(value))
            entry.grid(row=row, column=col, sticky="ew", padx=2, pady=2)
            entry.bind("<MouseWheel>", self.scroll_table)
            entries.append(entry)

        delete = ttk.Button(
            self.grid_frame, text="Delete", command=lambda: self.remove(row)
        )
        delete.grid(row=row, column=len(COLUMNS), padx=3, pady=2)
        delete.bind("<MouseWheel>", self.scroll_table)
        self.rows[row] = entries, delete

        return entries[0]

    def add(self):
        next_values = []
        for col in (0, 1):
            numbers = [cells[col].get().strip() for cells, _ in self.rows.values()]
            next_values.append(
                max(
                    (int(n) for n in numbers if n.isascii() and n.isdecimal()),
                    default=0,
                )
                + 1
            )

        first = self.insert_row(
            (*next_values, next(iter(CAPACITIES["limited"])), 30, LAB_MINUTES, 1, 1, 0)
        )
        self.update_idletasks()
        self.canvas.yview_moveto(1)
        first.focus_set()

    def remove(self, row):
        entries, delete = self.rows.pop(row)
        for widget in (*entries, delete):
            widget.destroy()
