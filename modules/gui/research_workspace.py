import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue
from tkinter import messagebox, ttk
from uuid import uuid4

from modules.config import RESULTS
from modules.experiments.comparison import compare_records
from modules.experiments.exports import save_json
from modules.experiments.sessions import snapshot

from .experiments_tab import ExperimentsTab
from .live_tab import LiveTab
from .request_log_tab import RequestLogTab
from .results_tab import ResultsTab


class ResearchWindow:
    def __init__(self, root, storage=RESULTS / "research"):
        self.root, self.storage = root, Path(storage)
        self.sessions = self.storage / "sessions"
        self.sessions.mkdir(parents=True, exist_ok=True)
        self.session_id = None
        self.day = None
        self.result = None
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.future = None
        root.title("Laboratory queue research")
        root.geometry("1160x780")
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True)
        self.live = LiveTab(self.tabs)
        self.tabs.add(self.live, text="Live Queue")

        self.log = RequestLogTab(self.tabs, self)
        self.exp = ExperimentsTab(self.tabs, self)
        self.results = ResultsTab(self.tabs, self)
        self.tabs.add(self.log, text="Request Log")
        self.tabs.add(self.exp, text="Experiments")
        self.tabs.add(self.results, text="Results")
        self.live.on_change = self.changed
        self.changed(self.live)
        self.tabs.bind(
            "<<NotebookTabChanged>>",
            lambda _: (
                self.log.show_log() if self.tabs.select() == str(self.log) else None
            ),
        )
        root.protocol("WM_DELETE_WINDOW", self.close)

    @property
    def current_path(self):
        return self.sessions / (self.session_id + ".json")

    def changed(self, live):
        if live.day is not self.day:
            self.day = live.day
            self.session_id = uuid4().hex
            self.last_state = None
        state = (self.day.now, len(self.day.events))
        if state != self.last_state:
            self.record = snapshot(self.day, self.session_id, live.generated_count)
            save_json(self.current_path, self.record)
            self.last_state = state
        if (
            self.tabs.select() == str(self.log)
            and self.log.selected.get() == "Current day"
        ):
            self.log.show_log()

    def submit(self, records, days=1):
        if self.future is not None:
            messagebox.showinfo("Comparison", "A comparison is already running.")
            return
        self.tabs.select(self.exp)
        self.exp.progress.configure(value=0)
        self.exp.status.set("Preparing experiment...")
        self.updates = SimpleQueue()

        workers = min(6, max(1, (os.cpu_count() or 2) - 1)) if days >= 6 else 1

        def report(day_index, position, policy_count, stage):
            if policy_count:
                fraction = (day_index + position / policy_count) / days
                message = (
                    f"Day {day_index + 1:,} of {days:,}   |   {stage}   |   "
                    f"Policy {position + 1} of {policy_count}"
                )
                if workers > 1:
                    message = f"{day_index:,} of {days:,} days collected   |   {stage}"
                self.updates.put((fraction * 100, message))
            else:
                self.updates.put((None, stage))

        self.future = self.pool.submit(
            lambda: compare_records(
                records(), self.storage / "runs", progress=report, workers=workers
            )
        )
        self.root.after(100, self.poll)

    def poll(self):
        # Only the Tk thread updates widgets. Skip stale messages on fast runs.
        latest = None
        while not self.updates.empty():
            latest = self.updates.get()
        if latest:
            value, message = latest
            if value is None:
                self.exp.progress.configure(mode="indeterminate")
                self.exp.progress.start()
            else:
                self.exp.progress.configure(value=value)
                message = f"{int(value)}% of simulations complete   |   {message}"
            self.exp.status.set(message)
        if not self.future.done():
            self.root.after(100, self.poll)
            return
        self.exp.progress.stop()
        self.exp.progress.configure(mode="determinate", value=0)
        try:
            self.result = self.future.result()
            self.results.file.set(
                "comparison.csv"
                if (self.result / "comparison.csv").exists()
                else "policy_metrics.csv"
            )
            self.results.show_results()
            self.tabs.select(self.results)
            self.exp.progress.configure(value=100)
            self.exp.status.set("100% complete. Comparison saved.")
        except Exception as exc:  # noqa: BLE001
            self.exp.status.set("Comparison failed.")
            messagebox.showerror("Comparison", str(exc))
        self.future = None

    def close(self):
        if self.future is not None:
            messagebox.showinfo(
                "Comparison", "Close after the active comparison finishes."
            )
            return
        self.live.pause()
        self.pool.shutdown(wait=False)
        self.root.destroy()
