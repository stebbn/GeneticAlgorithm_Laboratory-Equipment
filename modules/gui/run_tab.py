import tkinter as tk
from dataclasses import asdict
from math import isfinite
from tkinter import ttk

from modules.config import QUICK_GA, GAConfig, Weights

TESTS = {
    "All correctness tests": "test_*.py",
    "Scheduling tests": "test_scheduler.py",
    "Simulation tests": "test_simulation.py",
    "GA tests": "test_genetic_algorithm.py",
}
DESCRIPTIONS = {
    "Custom dataset": "Compare FCFS, buffered FCFS, and GA on the requests and lab settings in Data.",
    "Quick": "Generate matched datasets for three request volumes and three disruption levels.",
    "Comprehensive": "Compare all request volumes, capacity settings, and disruption levels.",
    "All correctness tests": "Run all project tests, including CSV and export checks.",
    "Scheduling tests": "Check equipment compatibility, reservation timing, and unscheduled requests.",
    "Simulation tests": "Check attendance, overruns, cascading delays, and closing time.",
    "GA tests": "Check permutation operators, reproducibility, and equivalent schedules.",
}


class RunTab(ttk.Frame):
    def __init__(self, parent, start):
        super().__init__(parent, padding=14)
        self.mode = tk.StringVar(value="Custom dataset")
        selector = ttk.Combobox(
            self,
            values=list(DESCRIPTIONS),
            textvariable=self.mode,
            state="readonly",
            width=30,
        )
        selector.pack(anchor="w")
        selector.bind("<<ComboboxSelected>>", lambda event: self.defaults())
        self.description = ttk.Label(self)
        self.description.pack(anchor="w", pady=8)
        self.form = ttk.Frame(self)
        self.form.pack(anchor="w")
        self.values = {}
        self.button = ttk.Button(self, text="Run", command=start)
        self.button.pack(anchor="w", pady=12)
        self.defaults()

    def defaults(self):
        mode = self.mode.get()
        self.description.configure(text=DESCRIPTIONS[mode])
        for child in self.form.winfo_children():
            child.destroy()
        self.values.clear()
        if mode in TESTS:
            return
        full = mode == "Comprehensive"
        defaults = dict(
            seed=171,
            repetitions=3 if full else 1,
            testing_runs=200 if full else 60,
            **asdict(GAConfig() if full else QUICK_GA),
            **asdict(Weights()),
        )
        for i, (name, value) in enumerate(defaults.items()):
            row, col = divmod(i, 2)
            ttk.Label(self.form, text=name.replace("_", " ").capitalize()).grid(
                row=row, column=col * 2, sticky="w", padx=5
            )
            var = tk.StringVar(value=str(value))
            ttk.Entry(self.form, textvariable=var, width=10).grid(
                row=row, column=col * 2 + 1, pady=3
            )
            self.values[name] = (var, type(value))

    def options(self):
        options = {}
        for name, (var, convert) in self.values.items():
            try:
                options[name] = convert(var.get())
            except ValueError:
                raise ValueError(f"Invalid {name.replace('_', ' ')}.") from None
        config = GAConfig(**{k: options.pop(k) for k in asdict(GAConfig())})
        weights = Weights(**{k: options.pop(k) for k in asdict(Weights())})
        if (
            options["seed"] < 0
            or min(
                options["repetitions"], options["testing_runs"], config.monte_carlo_runs
            )
            < 1
        ):
            raise ValueError("Use a nonnegative seed and positive run counts.")
        if not all(isfinite(v) and v >= 0 for v in asdict(weights).values()):
            raise ValueError("Weights must be finite and nonnegative.")
        return dict(**options, config=config, weights=weights)
