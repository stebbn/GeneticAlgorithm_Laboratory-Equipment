import json
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from modules.config import QUICK_GA
from modules.experiments.exports import load_json
from modules.experiments.study import SCENARIOS
from modules.experiments.study import records as study_records
from modules.experiments.workloads import PROFILES
from modules.scheduling.models import validate_service
from modules.scheduling.scheduler import QUEUE_POLICIES


WORKLOAD_HELP = {
    "uniform": "Requests arrive throughout the day with a range of durations.",
    "high": "Twice the base arrivals per day to test congestion.",
    "mixed": "A mix of short and long requests tests how each group fares.",
    "stress": "Long jobs arrive first. Short jobs keep arriving to test postponement.",
    "uncertain": "Default overruns add 20–85% of estimated time.",
    "low": "One quarter of the base arrivals per day, rounded down.",
}


class ExperimentsTab(ttk.Frame):
    def __init__(self, parent, workspace):
        super().__init__(parent, padding=8)
        self.workspace = workspace
        replay = ttk.LabelFrame(self, text="Replay a completed day", padding=8)
        replay.pack(fill="x")
        ttk.Button(
            replay,
            text="Compare current day",
            command=lambda: self.compare_saved(self.workspace.current_path),
        ).pack(side="left")
        ttk.Button(replay, text="Compare saved day...", command=self.choose_day).pack(
            side="left", padx=8
        )
        ttk.Label(
            replay,
            text="Replay the recorded requests and settings under each policy.",
            wraplength=470,
        ).pack(side="left")

        form = ttk.LabelFrame(self, text="Generate new days", padding=10)
        form.pack(fill="x", pady=12)
        form.columnconfigure(2, weight=1)
        ttk.Label(
            form,
            text="Each policy gets the same arrivals and actual service times. "
            "Equipment and opening hours come from Live Queue.",
            wraplength=820,
        ).grid(row=0, columnspan=3, sticky="w", pady=(0, 10))
        self.inputs = []
        for i, (label, value) in enumerate(
            (
                ("Starting seed", "171"),
                ("Days per condition", "30"),
                ("Base arrivals per day", "40"),
            ),
            start=1,
        ):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w")
            var = tk.StringVar(value=value)
            ttk.Entry(form, textvariable=var, width=10).grid(row=i, column=1)
            self.inputs.append(var)
        self.settings = {}
        for row, (key, value) in enumerate(
            (
                ("Workload", "uniform"),
                ("Threshold", 120),
                ("Weights", "0.45 0.35 0.20"),
                ("Aging constant", 60),
                ("Population", 10),
                ("Generations", 8),
                ("MC samples", 12),
            ),
            4,
        ):
            ttk.Label(form, text=key).grid(row=row, column=0, sticky="w")
            variable = tk.StringVar(value=value)
            self.settings[key] = variable
            widget = (
                ttk.Combobox(
                    form, values=SCENARIOS, textvariable=variable, state="readonly"
                )
                if key == "Workload"
                else ttk.Entry(form, textvariable=variable, width=42)
            )
            widget.grid(row=row, column=1, sticky="w")
        ttk.Label(form, text="Policies").grid(row=11, column=0, sticky="w")
        choices = ttk.Frame(form)
        choices.grid(row=11, column=1, sticky="w", pady=4)
        self.policy_checks = {}
        for index, policy in enumerate(QUEUE_POLICIES):
            checked = tk.BooleanVar(value=True)
            self.policy_checks[policy] = checked
            ttk.Checkbutton(choices, text=policy, variable=checked).grid(
                row=index // 3, column=index % 3, sticky="w", padx=(0, 10)
            )

        self.workload_help = tk.StringVar()
        hints = [
            "Reuse the seed and settings to reproduce the same workloads.",
            "Number of independent days for each scenario.",
            "High demand doubles this count. Low demand uses a quarter.",
            self.workload_help,
            "A wait longer than this many minutes counts as excessive.",
            "Weights for mean wait, excess wait and incompletion, in order. They must sum to 1.",
            "In minutes. Smaller values give older requests more priority in Aging-SPT.",
            "Number of candidate queue orders in each GA generation.",
            "Number of times the GA breeds a new population.",
            "Monte Carlo trials per candidate to account for uncertain service times.",
            "Check the policies to include in new experiments. Select at least one.",
        ]
        for row, hint in enumerate(hints, start=1):
            options = (
                {"text": hint} if isinstance(hint, str) else {"textvariable": hint}
            )
            ttk.Label(form, wraplength=410, **options).grid(
                row=row, column=2, sticky="w", padx=12, pady=3
            )

        service = ttk.LabelFrame(
            form, text="Return probabilities and duration changes", padding=5
        )
        service.grid(row=12, columnspan=3, sticky="ew")
        self.profile = tk.StringVar(value="balanced")
        selector = ttk.Combobox(
            service,
            values=list(PROFILES),
            state="readonly",
            textvariable=self.profile,
            width=18,
        )
        selector.grid(row=0, column=0, padx=5)
        self.service_fields = []
        for index, label in enumerate(
            (
                "Early probability",
                "Late probability",
                "Early min",
                "Early max",
                "Late min",
                "Late max",
            )
        ):
            variable = tk.StringVar()
            self.service_fields.append(variable)
            ttk.Label(service, text=label).grid(row=0, column=index + 1, padx=5)
            ttk.Entry(service, textvariable=variable, width=9).grid(
                row=1, column=index + 1
            )
        ttk.Label(
            service,
            text="Use fractions. Blank late bounds use workload defaults. Legacy draws a late probability per request.",
        ).grid(row=2, columnspan=7, sticky="w")
        selector.bind("<<ComboboxSelected>>", self.load_profile)
        self.load_profile()

        self.single_summary = tk.StringVar()
        self.all_summary = tk.StringVar()
        for row, (label, action, summary) in enumerate(
            (
                ("Run selected scenario", self.generate, self.single_summary),
                (
                    f"Run all {len(SCENARIOS)} scenarios",
                    lambda: self.generate(True),
                    self.all_summary,
                ),
            ),
            start=13,
        ):
            ttk.Button(form, text=label, command=action).grid(
                row=row, column=0, sticky="ew", pady=4
            )
            ttk.Label(form, textvariable=summary, wraplength=650).grid(
                row=row, column=1, columnspan=2, sticky="w", padx=10
            )
        for variable in (
            self.inputs[1],
            self.settings["Workload"],
            *self.policy_checks.values(),
        ):
            variable.trace_add("write", self.update_summary)
        self.update_summary()
        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.pack(fill="x", pady=(0, 4))
        self.status = tk.StringVar()
        ttk.Label(self, textvariable=self.status).pack(anchor="w")

    def load_profile(self, event=None):
        early, late = PROFILES[self.profile.get()]
        for field, value in zip(
            self.service_fields, (early, late, 0.1, 0.4, None, None)
        ):
            field.set("" if value is None else str(value))

    def service_options(self):
        profile = self.profile.get()
        early, late, low, high, minimum, maximum = [
            v.get().strip() for v in self.service_fields
        ]
        early = float(early)
        late = None if profile == "legacy" and not late else float(late)
        reduction = (float(low), float(high))
        magnitude = (float(minimum), float(maximum)) if minimum or maximum else None
        validate_service(
            early, 0.85 if late is None else late, reduction, magnitude or (0.1, 0.4)
        )
        return dict(
            profile=profile,
            early_probability=early,
            probability=late,
            reduction=reduction,
            magnitude=magnitude,
        )

    def selected_policies(self):
        return [name for name, checked in self.policy_checks.items() if checked.get()]

    def update_summary(self, *_):
        workload = self.settings["Workload"].get()
        self.workload_help.set(WORKLOAD_HELP[workload])
        policies = self.selected_policies()
        try:
            days = int(self.inputs[1].get())
        except ValueError:
            days = 0
        for summary, name, count in (
            (self.single_summary, workload.capitalize(), days),
            (
                self.all_summary,
                "Controlled study across all workloads",
                days * len(SCENARIOS),
            ),
        ):
            text = name
            if not policies:
                text += "  |  Select at least one policy"
            elif days > 0:
                unit = "day" if count == 1 else "days"
                runs = count * len(policies)
                text += f"  |  {count:,} {unit}  |  {runs:,} policy {'run' if runs == 1 else 'runs'}"
            summary.set(text)

    def choose_day(self):
        path = filedialog.askopenfilename(
            initialdir=self.workspace.sessions, filetypes=[("Saved day", "*.json")]
        )
        if path:
            self.compare_saved(Path(path))

    def compare_saved(self, path):
        try:
            record = json.loads(load_json(path))
            complete = record["status"] == "complete"
        except (OSError, ValueError, TypeError, KeyError) as exc:
            messagebox.showerror("Saved day", f"Could not read the session: {exc}")
            return
        if not complete:
            messagebox.showinfo(
                "Partial day", "Finish the day before comparing policies."
            )
            return
        self.workspace.submit(lambda: [record])

    def generate(self, controlled=False):
        try:
            seed, repetitions, count = (int(v.get()) for v in self.inputs)
            if min(seed, count) < 0 or repetitions < 1:
                raise ValueError(
                    "Use nonnegative seeds and arrivals and at least one day"
                )
        except ValueError as exc:
            messagebox.showerror("Experiment settings", str(exc))
            return
        try:
            options = self.service_options()
            settings = {k: v.get() for k, v in self.settings.items()}
            w, s, i = map(float, settings["Weights"].split())
            config = replace(
                QUICK_GA,
                threshold=float(settings["Threshold"]),
                wait_weight=w,
                starvation_weight=s,
                incomplete_weight=i,
                aging_constant=float(settings["Aging constant"]),
                population_size=int(settings["Population"]),
                generations=int(settings["Generations"]),
                monte_carlo_runs=int(settings["MC samples"]),
            )
            policies = self.selected_policies()
            if not policies:
                raise ValueError("Select at least one policy.")
            patterns = SCENARIOS if controlled else [settings["Workload"]]
            horizon, machines = (
                self.workspace.day.lab.minutes,
                self.workspace.record["machines"].copy(),
            )
            opening = self.workspace.record["opening"]
            config.prolonged_threshold(horizon)
        except ValueError as exc:
            messagebox.showerror("Experiment settings", str(exc))
            return
        self.workspace.submit(
            lambda: study_records(
                patterns,
                repetitions,
                seed,
                count,
                config,
                policies,
                horizon=horizon,
                machines=machines,
                opening=opening,
                **options,
            ),
            days=len(patterns) * repetitions,
        )
