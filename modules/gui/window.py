import csv
import io
import os
import sys
import tkinter as tk
import unittest
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
from threading import Thread
from tkinter import messagebox, ttk

from modules.config import ROOT
from modules.gui.data_tab import DataTab
from modules.gui.results_tab import ResultsTab
from modules.gui.run_tab import TESTS, RunTab


def run_checks(mode, directory):
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"), pattern=TESTS[mode]
    )
    rows = []

    class Result(unittest.TextTestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            rows.append((test.id(), "PASS", ""))

        def addFailure(self, test, err):
            super().addFailure(test, err)
            rows.append((test.id(), "FAIL", self.failures[-1][1]))

        def addError(self, test, err):
            super().addError(test, err)
            rows.append((test.id(), "ERROR", self.errors[-1][1]))

        def addSubTest(self, test, subtest, err):
            super().addSubTest(test, subtest, err)
            if err:
                rows.append((subtest.id(), "FAIL", self._exc_info_to_string(err, test)))

    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2, resultclass=Result).run(
        suite
    )
    (directory / "test_log.txt").write_text(
        f"{mode}\nTests run: {result.testsRun}\nPassed: {sum(r[1] == 'PASS' for r in rows)}\n"
        f"Failures: {len(result.failures)}\nErrors: {len(result.errors)}\n"
        + log.getvalue(),
        encoding="utf-8",
    )
    with (directory / "test_results.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(("Test", "Outcome", "Details"))
        writer.writerows(rows)


class Window:
    def __init__(self, root):
        self.root = root
        root.title("Laboratory reservation scheduler")
        root.geometry("1040x680")

        self.temp = TemporaryDirectory()
        self.events = Queue()
        self.count = 0
        self.running = False
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True)
        self.data = DataTab(self.tabs)
        self.run = RunTab(self.tabs, self.start)
        self.results = ResultsTab(self.tabs)

        for tab, label in [
            (self.data, "Data"),
            (self.run, "Run"),
            (self.results, "Results"),
        ]:
            self.tabs.add(tab, text=label)
        self.status = tk.StringVar(value="Ready")
        ttk.Label(root, textvariable=self.status, padding=6).pack(anchor="w")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        if self.running:
            messagebox.showinfo(
                "Run in progress", "Close the window after the current run finishes."
            )
            return
        self.temp.cleanup()
        self.root.destroy()

    def start(self):
        mode = self.run.mode.get()

        try:
            custom = self.data.snapshot() if mode == "Custom dataset" else None
            options = {} if mode in TESTS else self.run.options()
        except (ValueError, csv.Error) as error:
            messagebox.showerror("Run settings", str(error))
            return

        self.count += 1
        directory = Path(self.temp.name) / str(self.count)
        directory.mkdir()
        self.running = True
        self.run.button.configure(state="disabled")
        self.status.set(f"Running {mode}...")

        def work():
            try:
                if mode in TESTS:
                    run_checks(mode, directory)
                else:
                    from modules.experiments.benchmark import run_benchmark

                    run_benchmark(
                        directory,
                        **options,
                        quick=mode != "Comprehensive",
                        custom=custom,
                        progress=lambda msg: self.events.put(("progress", msg)),
                    )
                self.events.put(("done", directory))
            except Exception as error:
                self.events.put(("error", str(error)))

        Thread(target=work, daemon=True).start()
        self.root.after(100, self.poll)

    def poll(self):
        while True:
            try:
                kind, value = self.events.get_nowait()
            except Empty:
                self.root.after(100, self.poll)
                return
            if kind == "progress":
                self.status.set(value)
                continue
            self.running = False
            self.run.button.configure(state="normal")
            if kind == "done":
                self.results.load(value)
                self.tabs.select(self.results)
                self.status.set("Run complete")
            else:
                self.status.set("Run failed")
                messagebox.showerror("Run failed", value)
            return


def launch():
    if os.name == "nt":
        libraries = Path(sys.base_prefix) / "tcl"
        for variable, folder, script in (
            ("TCL_LIBRARY", f"tcl{tk.TclVersion}", "init.tcl"),
            ("TK_LIBRARY", f"tk{tk.TkVersion}", "tk.tcl"),
        ):
            directory = libraries / folder
            if (directory / script).is_file():
                os.environ.setdefault(variable, str(directory))

    root = tk.Tk()
    app = Window(root)
    root.mainloop()
