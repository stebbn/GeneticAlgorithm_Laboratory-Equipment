import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt

from modules.config import DISRUPTIONS

COLORS = ("#35678c", "#aa642d", "#237865")


def save(figure, path):
    figure.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(figure)


def gantt(output, lab, schedule, method):
    figure, axis = plt.subplots(figsize=(12, 4), layout="constrained")
    machines = sorted(machine.id for machine in lab.machines)
    positions = {machine: i for i, machine in enumerate(machines)}

    axis.barh([], [], color=COLORS[0], label="Reservation")
    if any(r.buffer for r in schedule.reservations):
        axis.barh([], [], color="#c5d0d8", label="Buffer")

    for r in schedule.reservations:
        row = positions[r.machine.id]
        axis.barh(row, r.end - r.start, left=r.start, height=0.60, color=COLORS[0])
        axis.barh(row, r.buffer, left=r.end, height=0.60, color="#c5d0d8")
        axis.text(
            (r.start + r.end) / 2,
            row,
            str(r.request.id),
            ha="center",
            va="center",
            color="white",
            fontsize=8,
        )

    axis.set(
        yticks=range(len(machines)),
        yticklabels=machines,
        xlim=(0, lab.minutes),
        xlabel="Minutes after opening",
        title=f"{method} planned timetable",
    )
    axis.invert_yaxis()
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    save(figure, output / f"{method.lower()}_gantt.png")


def performance(output, name, data, metrics, methods, condition=None, levels=None):
    figure, axes = plt.subplots(2, 4, figsize=(14, 7), layout="constrained")
    for axis, metric in zip(axes.flat, metrics):
        if condition is None:
            means = data.groupby("method")[metric].mean().reindex(methods)
            axis.bar(methods, means, color=COLORS)
            axis.tick_params(axis="x", labelsize=8)
        else:
            for method, color in zip(methods, COLORS):
                group = data[data["method"] == method].groupby(condition)[metric].mean()
                axis.plot(
                    list(levels), group.reindex(levels), "o-", color=color, label=method
                )
        axis.set_title(metric, fontsize=10)
        axis.grid(axis="y", alpha=0.25)

    legend_axis = axes.flat[-1]
    legend_axis.axis("off")
    if condition:
        handles, labels = axes.flat[0].get_legend_handles_labels()
        legend_axis.legend(handles, labels, loc="center")
    figure.suptitle(name)
    save(figure, output / (name.lower().replace(" ", "_") + ".png"))


def save_charts(output, lab, schedules, history, data, metrics, methods):
    for method in ("FCFS", "GA"):
        gantt(output, lab, schedules[method], method)

    figure, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    for field, label in (
        ("best_fitness", "Best"),
        ("average_fitness", "Population mean"),
    ):
        axis.plot(history["generation"], history[field], label=label)
    axis.set(
        xlabel="Generation", ylabel="Mean training scenario fitness", title="GA fitness"
    )
    axis.legend()
    save(figure, output / "ga_fitness.png")

    performance(output, "Performance by method", data, metrics, methods)
    if set(data["disruption"]) == {"custom"}:
        return
    performance(
        output,
        "Performance by request volume",
        data,
        metrics,
        methods,
        "requests",
        sorted(data["requests"].unique()),
    )
    performance(
        output,
        "Performance by disruption",
        data,
        metrics,
        methods,
        "disruption",
        tuple(DISRUPTIONS),
    )
