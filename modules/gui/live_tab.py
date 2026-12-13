import tkinter as tk
from tkinter import messagebox, ttk

from modules.config import DEFAULT_MACHINES
from modules.experiments.sessions import hhmm
from modules.experiments.workloads import workload
from modules.gui.live_gantt import LiveGantt
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest
from modules.scheduling.preparation import preparation_rules
from modules.scheduling.projection import POLICIES


def clock_minutes(value):
    hours, minutes = map(int, value.split(":"))
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise ValueError("Enter a time as HH:MM")
    return hours * 60 + minutes


class LiveTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=8)
        self.timer = None
        self.day = None
        self.on_change = None

        settings = ttk.Frame(self)
        settings.pack(fill="x")

        def entry(frame, label, value, width):
            ttk.Label(frame, text=label).pack(side="left", padx=(5, 2))
            var = tk.StringVar(value=value)
            ttk.Entry(frame, textvariable=var, width=width).pack(side="left")
            return var

        self.opening = entry(settings, "Open", "09:00", 6)
        self.closing = entry(settings, "Close", "17:00", 6)
        self.counts = {
            k: entry(settings, k, str(v), 3) for k, v in DEFAULT_MACHINES.items()
        }
        ttk.Button(settings, text="New day", command=self.new_day).pack(
            side="left", padx=6
        )

        arrivals = ttk.Frame(self)
        arrivals.pack(fill="x")
        self.random_count = entry(
            arrivals, "Random arrivals per day (0 for manual only)", "0", 5
        )
        self.seed = entry(arrivals, "Seed", "171", 8)

        ttk.Label(arrivals, text="Preparation").pack(side="left", padx=5)
        self.preparation = ttk.Combobox(
            arrivals,
            values=("none", "fixed", "sequence", "reset"),
            state="readonly",
            width=12,
        )
        self.preparation.set("sequence")
        self.preparation.pack(side="left")
        controls = ttk.Frame(self)
        controls.pack(fill="x", pady=7)
        self.clock = tk.StringVar()
        ttk.Label(controls, textvariable=self.clock, width=22).pack(side="left")

        for label, action in (
            ("Run / Resume", self.run),
            ("Pause", self.pause),
            ("Next event", self.step),
        ):
            ttk.Button(controls, text=label, command=action).pack(side="left")
        ttk.Label(controls, text="Speed").pack(side="left", padx=(12, 2))
        self.speed = tk.IntVar(value=1)
        tk.Scale(
            controls,
            from_=1,
            to=16,
            orient="horizontal",
            showvalue=False,
            variable=self.speed,
            command=self.change_speed,
            length=140,
        ).pack(side="left")
        self.speed_label = tk.StringVar(value="1×")
        ttk.Label(controls, textvariable=self.speed_label, width=4).pack(side="left")

        form = ttk.Frame(self)
        form.pack(fill="x")

        self.kind = ttk.Combobox(form, state="readonly", width=20)
        self.kind.pack(side="left")
        self.configuration = ttk.Combobox(
            form, values=("UV", "Visible"), width=10, state="readonly"
        )
        self.configuration.set("UV")
        self.configuration.pack(side="left", padx=5)
        self.kind.bind("<<ComboboxSelected>>", self.update_configuration)
        self.duration = entry(form, "Estimated use (min)", "30", 5)
        ttk.Button(form, text="Join queue", command=self.join).pack(side="left", padx=6)
        self.tables = []
        views = ttk.Notebook(self)
        views.pack(fill="both", expand=True)
        detail = ttk.Frame(views)
        comparison = ttk.Frame(views)
        views.add(detail, text="GA-Fair detail")
        views.add(comparison, text="Compare live")
        canvas = tk.Canvas(comparison, highlightthickness=0)
        scroll = ttk.Scrollbar(comparison, command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        canvas.pack(fill="both", expand=True)
        stack = ttk.Frame(canvas)
        window = canvas.create_window(0, 0, window=stack, anchor="nw")
        canvas.bind(
            "<Configure>", lambda e: canvas.itemconfigure(window, width=e.width)
        )
        stack.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        self.charts = {}
        for policy in POLICIES:
            chart = LiveGantt(stack)
            chart.pack(fill="x")
            self.charts[policy] = chart
        self.gantt = LiveGantt(detail)
        self.gantt.pack(fill="both", expand=True, pady=4)

        for title, columns in (
            ("Machines", ("Machine", "Occupant", "Started")),
            (
                "Queue and outcomes",
                (
                    "ID",
                    "Equipment",
                    "Requested at",
                    "Estimate (min)",
                    "Wait so far (min)",
                    "Plan position",
                    "Status",
                    "Machine",
                    "Start",
                ),
            ),
        ):
            box = ttk.LabelFrame(detail, text=title)
            box.pack(fill="both", expand=True, pady=4)
            tree = ttk.Treeview(box, columns=columns, show="headings", height=5)

            for col in columns:
                tree.heading(col, text=col)
                tree.column(col, width=90)
            scroll = ttk.Scrollbar(box, command=tree.yview)
            tree.configure(yscrollcommand=scroll.set)

            scroll.pack(side="right", fill="y")
            tree.pack(fill="both", expand=True)

            self.tables.append(tree)
        self.new_day()

    def update_configuration(self, event=None):
        self.configuration.configure(
            state="readonly" if self.kind.get() == "Spectrophotometer" else "disabled"
        )

    def new_day(self):
        try:
            opening, closing = map(
                clock_minutes, (self.opening.get(), self.closing.get())
            )
            counts = {k: int(v.get()) for k, v in self.counts.items()}
            if min(counts.values()) < 0:
                raise ValueError("Machine counts must be nonnegative")
            enabled = {k: v for k, v in counts.items() if v}
            if not enabled:
                raise ValueError("Enable at least one machine")
            count, seed = int(self.random_count.get()), int(self.seed.get())
            trace = workload(count, opening, closing, enabled, seed)
            lab = Lab.from_counts(enabled, closing - opening)
            mode = self.preparation.get()
            days = {
                p: LiveDay(
                    lab,
                    opening,
                    seed,
                    p,
                    trace=trace,
                    preparation=preparation_rules(mode),
                )
                for p in POLICIES
            }
            day = days["GA-Fair"]
        except ValueError as exc:
            messagebox.showerror("Live day", str(exc))
            return
        if (
            self.day
            and self.day.requests
            and self.day.now < self.day.closing
            and not messagebox.askyesno(
                "New day",
                "End this partial session and start a new day? Its records will stay saved.",
            )
        ):
            return

        self.pause()
        self.preparation_mode = mode
        self.day = day
        self.days = days
        self.generated_count = count
        self.next_manual_id = count + 1
        kinds = [k for k, count in counts.items() if count]

        self.kind.configure(values=kinds)
        self.kind.set(kinds[0])
        self.update_configuration()
        self.refresh()

    def join(self):
        day = self.day
        try:
            r = QueueRequest(
                self.next_manual_id,
                day.now,
                self.kind.get(),
                int(self.duration.get()),
                configuration=self.configuration.get()
                if self.kind.get() == "Spectrophotometer"
                else "default",
            )
            day.add(r)
            for simulation in self.days.values():
                if simulation is not day:
                    simulation.add(r, day.actual[r.id])
            self.next_manual_id += 1
        except ValueError as exc:
            messagebox.showerror("Join queue", str(exc))
            return
        self.refresh()

    def pause(self):
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.timer = None
        if self.day:
            self.refresh()

    def change_speed(self, value):
        self.speed_label.set(f"{int(float(value))}×")
        if self.timer is not None:
            self.after_cancel(self.timer)
            self.schedule_tick()

    def schedule_tick(self):
        self.timer = self.after(round(500 / self.speed.get()), self.tick)

    def run(self):
        if self.timer is None and self.day.now < self.day.closing:
            for day in self.days.values():
                day.dispatch()
            self.schedule_tick()
            self.refresh()

    def tick(self):
        self.timer = None
        target = self.day.now + 1
        for day in self.days.values():
            day.advance(target)
            if (
                day.now < day.closing
                and day.events
                and day.events[-1]["time"] == day.now
            ):
                day.dispatch()

        if self.day.now < self.day.closing:
            self.schedule_tick()
        self.refresh()

    def step(self):
        self.pause()
        for day in self.days.values():
            day.dispatch()
        target = min(day.next_event() for day in self.days.values())
        for day in self.days.values():
            day.advance(target)
            if (
                day.now < day.closing
                and day.events
                and day.events[-1]["time"] == day.now
            ):
                day.dispatch()
        self.refresh()

    def refresh(self):
        day = self.day
        state = (
            "Closed"
            if day.now == day.closing
            else ("Running" if self.timer else "Paused")
        )
        self.clock.set(f"{hhmm(day.now)}   {state}")
        machines, requests = self.tables

        for tree in self.tables:
            tree.delete(*tree.get_children())

        plans = {s.request.id: s for s in day.preview()}
        self.gantt.update_day(day, plans.values())
        for policy, sim in self.days.items():
            chart = self.charts[policy]
            completed = sum(v == "completed" for v in sim.outcomes.values())
            caption = f"{policy}   |   Waiting {len(sim.waiting)}   |   Completed {completed}   |   Wait so far {sim.waiting_minutes()} student-min"
            if sim.now == sim.closing:
                metrics = sim.metrics()
                mean = metrics["mean_wait_minutes"]
                caption += (
                    f"   |   Never started {metrics['never_started']}   |   Mean wait {mean:.1f} min"
                    if mean is not None
                    else "   |   No arrivals"
                )
            chart.configure(text=caption)
            chart.update_day(sim, sim.preview())
        assigned = {
            e["request"]: e["machine"] for e in day.events if e["event"] == "started"
        }

        for m in day.lab.machines:
            current = day.running.get(m.id)
            machines.insert(
                "",
                "end",
                values=(
                    m.id,
                    "Reset"
                    if m.id in day.resets
                    else (
                        f"Setup #{current[0].id}"
                        if m.id in day.preparing
                        else current[0].id
                    )
                    if current
                    else "Idle",
                    hhmm(current[1]) if current else "",
                ),
            )
        positions = {uid: index for index, uid in enumerate(plans, 1)}
        threshold = day.config.prolonged_threshold(day.lab.minutes)
        requests.tag_configure("Excessive waiting", background="#ffdddd")
        requests.tag_configure("Approaching threshold", background="#fff1c2")
        for i, r in day.requests.items():
            slot = plans.get(i)
            status = day.outcomes.get(
                i,
                "Running"
                if i in day.starts
                else ("Provisional" if slot else "Waiting"),
            )
            if i in day.setup_minutes and i not in day.starts:
                status = "Preparing"
            age = day.starts.get(i, day.now) - r.arrival
            if i in day.waiting:
                status = (
                    "Excessive waiting"
                    if age > threshold
                    else "Approaching threshold"
                    if age >= 0.8 * threshold
                    else "Waiting"
                )
            start = day.starts.get(i, slot.start + slot.preparation if slot else None)

            requests.insert(
                "",
                "end",
                tags=(status,),
                values=(
                    i,
                    r.equipment,
                    hhmm(r.arrival),
                    r.duration,
                    age,
                    positions.get(i, "No slot" if i in day.waiting else ""),
                    status,
                    assigned.get(i, slot.machine.id if slot else ""),
                    hhmm(start) if start is not None else "",
                ),
            )
        if self.on_change:
            self.on_change(self)

    on_change = None
