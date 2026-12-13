import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from modules.experiments.exports import load_json, write_csv
from modules.experiments.sessions import SERVICE_FIELDS, tables

from .table import Table


class RequestLogTab(ttk.Frame):
    def __init__(self, parent, workspace):
        super().__init__(parent, padding=8)
        self.workspace = workspace
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        self.selected = tk.StringVar(value="Current day")
        self.days = ttk.Combobox(
            bar,
            textvariable=self.selected,
            state="readonly",
            width=36,
            postcommand=self.list_days,
        )
        self.days.pack(side="left")
        self.days.bind("<<ComboboxSelected>>", lambda _: self.show_log())
        ttk.Button(bar, text="Export request log CSV", command=self.export_log).pack(
            side="left"
        )
        self.log_table = Table(self)

    def list_days(self):
        paths = sorted(
            self.workspace.sessions.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        self.days.configure(
            values=[
                "Current day",
                *(p.stem for p in paths if p != self.workspace.current_path),
            ]
        )

    def log_rows(self):
        if self.selected.get() == "Current day":
            record = self.workspace.record
            slots = self.workspace.day.preview()
        else:
            record = load_json(
                self.workspace.sessions / (self.selected.get() + ".json")
            )
            slots = ()
        if record.get("preparation") is None:
            return []
        return tables(record, record["policy"], record["events"], slots)[1]

    def show_log(self):
        fields = (
            "requested_at",
            "request_id",
            "source",
            "equipment",
            "configuration",
            "preparation_minutes",
            "reset_minutes",
            "duration_minutes",
            "actual_duration",
            "duration_difference",
            "return_type",
            "provisional_start",
            "actual_start",
            "actual_finish",
            "wait_minutes",
            "status",
            "excess_wait",
            "excessive",
            "duration_group",
            "service_minutes",
            "session_status",
        )
        self.log_table.show(fields, self.log_rows())

    def export_log(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile="request_log.csv"
        )
        if path:
            rows = self.log_rows()
            write_csv(Path(path), rows[0].keys() if rows else SERVICE_FIELDS, rows)
