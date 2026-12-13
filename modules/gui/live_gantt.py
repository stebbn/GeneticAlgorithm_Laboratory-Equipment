import tkinter as tk
from tkinter import ttk

from modules.experiments.sessions import hhmm
from modules.scheduling.monte_carlo import estimated_availability

COLORS = {
    "Idle": "#f2f4f6",
    "Preparation": "#da9d32",
    "Reset": "#9164b0",
    "Completed": "#526578",
    "Running": "#08745b",
    "Estimated finish": "#a9ddcb",
    "Provisional": "#cadcf9",
    "Unfinished": "#a34727",
}


class LiveGantt(ttk.LabelFrame):
    def __init__(self, parent):
        super().__init__(parent, text="Live timetable")
        self.day = None
        self.slots = ()
        legend = ttk.Frame(self)
        legend.pack(fill="x")
        for label, color in COLORS.items():
            tk.Label(legend, background=color, width=2).pack(side="left", padx=(8, 2))
            ttk.Label(legend, text=label).pack(side="left")
        self.axis = tk.Canvas(self, height=34, highlightthickness=0, bg="white")
        self.axis.pack(fill="x")
        self.chart = tk.Canvas(self, height=106, highlightthickness=0, bg="white")
        scroll = ttk.Scrollbar(self, command=self.chart.yview)
        self.chart.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", lambda _: self.draw())

    def update_day(self, day, slots):
        self.day, self.slots = day, slots
        self.draw()

    def draw(self):
        day = self.day
        c = self.chart
        width = c.winfo_width()
        if day is None or width < 160:
            return
        c.delete("all")
        self.axis.delete("all")
        opening = day.closing - day.lab.minutes
        left, right = 156, width - 28

        def x(minute):
            return left + (right - left) * (minute - opening) / day.lab.minutes

        lanes = {m.id: i * 26 for i, m in enumerate(day.lab.machines)}
        height = len(lanes) * 26
        c.configure(scrollregion=(0, 0, width, height))
        for machine, y in lanes.items():
            c.create_rectangle(
                left, y + 4, right, y + 22, fill=COLORS["Idle"], outline=""
            )
            c.create_text(5, y + 13, anchor="w", text=machine)
            c.create_line(left, y + 25, right, y + 25, fill="#e4e8ec")
        step = next(
            (
                s
                for s in (1, 5, 15, 30, 60, 120, 240, 480, 720)
                if s * (right - left) / day.lab.minutes >= 55
            ),
            1440,
        )
        ticks = [
            opening,
            *(
                t
                for t in range((opening // step + 1) * step, day.closing, step)
                if x(t) - left >= 45 and right - x(t) >= 45
            ),
            day.closing,
        ]
        for t in ticks:
            self.axis.create_text(x(t), 24, text=hhmm(t))
            c.create_line(x(t), 0, x(t), height, fill="#e4e8ec")

        def bar(machine, request, start, end, state):
            y = lanes[machine]
            a, b = x(start), x(min(end, day.closing))
            c.create_rectangle(
                a,
                y + 4,
                max(a + 1, b),
                y + 22,
                outline=COLORS[state],
                width=2,
                fill=COLORS[state],
                tags=(state,),
            )
            palette = ("#573681", "#d7ac45", "#247b99", "#bb445e", "#318256", "#924c22")
            c.create_line(
                a,
                y + 22,
                max(a + 1, b),
                y + 22,
                width=3,
                fill=palette[(request - 1) % len(palette)],
            )
            label = f"#{request}"
            if b - a >= len(label) * 8 + 6:
                ink = (
                    "#182a3d"
                    if state in ("Estimated finish", "Provisional")
                    else "white"
                )
                c.create_text((a + b) / 2, y + 13, text=label, fill=ink)

        for event in day.events:
            i = event["request"]
            if event["event"] == "preparing":
                bar(
                    event["machine"],
                    i,
                    event["time"],
                    day.starts.get(i, day.now),
                    "Preparation",
                )
            if event["event"] == "reset":
                bar(
                    event["machine"],
                    i,
                    event["time"],
                    min(day.now, event["time"] + day.reset_minutes[i]),
                    "Reset",
                )
            if event["event"] in ("completed", "unfinished"):
                i = event["request"]
                bar(
                    event["machine"],
                    i,
                    day.starts[i],
                    event["time"],
                    event["event"].capitalize(),
                )
        ready = estimated_availability(day.lab.machines, day.running, day.now)
        for machine, (request, start) in day.running.items():
            if start <= day.now:
                bar(machine, request.id, start, day.now, "Running")
            else:
                bar(machine, request.id, day.now, start, "Provisional")
            bar(
                machine,
                request.id,
                max(day.now, start),
                ready[machine],
                "Estimated finish",
            )
        for slot in self.slots:
            bar(slot.machine.id, slot.request.id, slot.start, slot.end, "Provisional")
        now = x(day.now)
        c.create_line(now, 0, now, height, fill="#ba283e", width=2, tags=("now",))
        self.axis.create_text(
            min(now, width - 42), 8, text=f"Now {hhmm(day.now)}", fill="#a31c33"
        )
