"""PNG figures derived from the saved matched-day tables."""

import csv
from collections import defaultdict
from statistics import mean, median, stdev

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure


def save_result_graphs(folder):
    fairness_figures(folder)
    with (folder / "policy_metrics.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = list(csv.DictReader(stream))
    groups = defaultdict(list)
    for row in rows:
        groups[row.get("condition", "Saved days"), row["policy"]].append(row)
    conditions = sorted({condition for condition, _ in groups})
    policies = list(dict.fromkeys(row["policy"] for row in rows))
    colors = {
        "GA": "#176b65",
        "FCFS": "#466897",
        "SPT": "#a75a16",
        "Random": "#775296",
        "EDF": "#a75a16",
    }
    current = "condition" in rows[0]
    for filename, title in (
        ("waiting_time", "Mean waiting time"),
        ("service_outcomes", "Service outcomes"),
    ):
        columns = min(2, len(conditions))
        height = (len(conditions) + columns - 1) // columns
        fig = Figure(figsize=(5.4 * columns, 3.5 * height + 0.8), layout="constrained")
        FigureCanvasAgg(fig)
        fig.suptitle(title, fontsize=17)
        for index, condition in enumerate(conditions):
            ax = fig.add_subplot(height, columns, index + 1)
            days = len(
                {r["session_id"] for p in policies for r in groups[condition, p]}
            )
            ax.set_title(
                f"{condition}  ·  {days} matched day{'s' if days != 1 else ''}",
                fontsize=11,
            )
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_axisbelow(True)
            ax.grid(axis="y", alpha=0.2)
            if filename == "waiting_time":
                for p in policies:
                    values = [
                        float(r["mean_wait_minutes"])
                        for r in groups[condition, p]
                        if r["mean_wait_minutes"]
                    ]
                    bars = ax.bar(p, mean(values) if values else 0, color=colors.get(p))
                    ax.bar_label(
                        bars,
                        labels=[f"{mean(values):.1f}" if values else "N/A"],
                        padding=3,
                    )
                ax.margins(y=0.18)
                population = "all arrivals" if current else "students who started"
                ax.set_ylabel(f"Minutes per student\n({population}, daily means)")
            else:
                base = [0.0] * len(policies)
                for key, label, color in (
                    ("completed", "Completed", "#176b65"),
                    ("unfinished", "Unfinished", "#e9aa53"),
                    ("never_started", "Never started", "#9cacc4"),
                ):
                    values = [
                        mean(int(r[key]) for r in groups[condition, p])
                        for p in policies
                    ]
                    ax.bar(policies, values, bottom=base, color=color, label=label)
                    base = [a + b for a, b in zip(base, values)]
                ax.set_ylabel("Students per day (mean)")
                ax.legend(
                    loc="upper center",
                    bbox_to_anchor=(0.5, -0.11),
                    ncols=3,
                    fontsize=8,
                    frameon=False,
                )
        fig.savefig(folder / (filename + ".png"), dpi=170)


def fairness_figures(folder):
    """Export condition-specific figures and tables; daily rates get equal weight."""

    def read(name):
        with (folder / name).open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    metrics = read("policy_metrics.csv")
    if not metrics or "excessive_wait_rate" not in metrics[0]:
        return
    outcomes = read("service_outcomes.csv")
    bands = read("duration_groups.csv")
    decisions = read("decisions.csv")
    columns = (
        "mean_wait_minutes",
        "p95_wait_minutes",
        "max_wait_minutes",
        "excessive_wait_rate",
        "long_completion_rate",
        "completion_rate",
        "scheduling_seconds",
    )
    if "observed_early_rate" in metrics[0]:
        columns += (
            "generated_early_rate",
            "generated_normal_rate",
            "generated_late_rate",
            "observed_early_rate",
            "observed_normal_rate",
            "observed_late_rate",
            "observed_mean_absolute_error",
            "observed_saved_minutes",
            "observed_additional_minutes",
            "mean_squared_excess_wait",
            "never_started_rate",
        )
    policies = list(dict.fromkeys(r["policy"] for r in metrics))

    def average(rows, key):
        values = [float(r[key]) for r in rows if r[key] != ""]
        return mean(values) if values else float("nan")

    summaries = []
    distributions = []
    for number, condition in enumerate(
        dict.fromkeys(r["condition"] for r in metrics), 1
    ):
        rows = [r for r in metrics if r["condition"] == condition]
        ids = {r["session_id"] for r in rows}
        daily = {p: [r for r in rows if r["policy"] == p] for p in policies}

        def figure(name, title):
            fig = Figure(figsize=(7, 4.4), layout="constrained")
            FigureCanvasAgg(fig)
            ax = fig.subplots()
            ax.set_title(f"{condition} | {title}")
            return fig, ax, folder / f"{number:02}-{name}.png"

        for p in policies:
            for metric in daily[p][0] if daily[p] else ():
                if metric in ("condition", "policy", "session_id"):
                    continue
                values = [float(r[metric]) for r in daily[p] if r[metric] != ""]
                distributions.append(
                    {
                        "condition": condition,
                        "policy": p,
                        "metric": metric,
                        "days": len(daily[p]),
                        "available_days": len(values),
                        "mean": mean(values) if values else None,
                        "median": median(values) if values else None,
                        "sd": stdev(values) if len(values) > 1 else None,
                    }
                )
        for metric in columns:
            dimension = (
                "Service"
                if metric.startswith(("observed_", "generated_"))
                else "Efficiency"
                if metric in ("mean_wait_minutes", "completion_rate")
                else "Computation"
                if metric == "scheduling_seconds"
                else "Fairness"
            )
            summaries.append(
                dict(
                    condition=condition,
                    dimension=dimension,
                    metric=metric,
                    **{
                        p: average(daily[p], metric)
                        if any(r[metric] for r in daily[p])
                        else None
                        for p in policies
                    },
                )
            )
        for field, title in (
            ("excessive_wait_rate", "Excessive-wait fraction"),
            ("scheduling_seconds", "Scheduling seconds per day"),
        ):
            fig, ax, path = figure(field, title)
            ax.bar(policies, [average(daily[p], field) for p in policies])
            fig.savefig(path)

        def plot_wait_tails():
            fig, ax, path = figure("tails", "Daily waiting-time tails (minutes)")
            for field, label in (
                ("p95_wait_minutes", "95th percentile"),
                ("max_wait_minutes", "Maximum"),
            ):
                ax.plot(
                    policies,
                    [average(daily[p], field) for p in policies],
                    "o-",
                    label=label,
                )
            ax.legend()
            fig.savefig(path)

        def plot_wait_distribution():
            fig, ax, path = figure("distribution", "All-arrival waits (minutes)")
            for j, p in enumerate(policies, 1):
                waits = [
                    float(r["wait_minutes"])
                    for r in outcomes
                    if r["policy"] == p and r["session_id"] in ids
                ]
                if waits:
                    ax.boxplot(waits, positions=[j])
            ax.set_xticks(range(1, len(policies) + 1), policies)
            fig.savefig(path)

        def plot_duration_groups():
            for field in ("mean_wait_minutes", "completion_rate", "never_started_rate"):
                fig, ax, path = figure(
                    "duration-" + field,
                    field.replace("_", " ") + " by estimated duration",
                )
                for p in policies:
                    group = [
                        r
                        for r in bands
                        if r["policy"] == p and r["condition"] == condition
                    ]
                    ax.plot(
                        ["Short", "Medium", "Long"],
                        [
                            average([r for r in group if r["band"] == b], field)
                            for b in ("short", "medium", "long")
                        ],
                        "o-",
                        label=p,
                    )
                ax.legend()
                fig.savefig(path)

        def plot_tradeoff():
            fig, ax, path = figure("tradeoff", "Waiting and prolonged delay")
            for j, p in enumerate(policies):
                x, y = (
                    average(daily[p], "mean_wait_minutes"),
                    average(daily[p], "excessive_wait_rate"),
                )
                ax.scatter(x, y, label=p)
                ax.annotate(
                    p,
                    (x, y),
                    xytext=(2, 5 if j % 2 == 0 else -10),
                    textcoords="offset points",
                    fontsize=8,
                )
            ax.set_xlabel("Mean waiting time (minutes)")
            ax.set_ylabel("Excessive-wait fraction")
            ax.margins(0.2)
            fig.savefig(path)

        def plot_fitness():
            fig, ax, path = figure("fitness", "GA-Fair best fitness by generation")
            progress = defaultdict(list)
            for r in decisions:
                if r["session_id"] in ids and r["policy"] == "GA-Fair":
                    for j, value in enumerate(r["progression"].split()):
                        progress[j].append(float(value))
            ax.plot(list(progress), [mean(progress[j]) for j in progress], "o-")
            ax.set_xlabel("Generation")
            ax.set_ylabel("Mean best fitness across search decisions")
            fig.savefig(path)

        if "observed_early_rate" in metrics[0]:
            fig, ax, path = figure("returns", "Generated vs completed returns")
            labels = ["Generated", *policies]
            base = [0.0] * len(labels)
            for outcome, color in (
                ("early", "#217b67"),
                ("normal", "#8ca5c6"),
                ("late", "#d69136"),
            ):
                rates = [average(rows, "generated_" + outcome + "_rate")]
                rates.extend(
                    average(daily[p], "observed_" + outcome + "_rate") for p in policies
                )
                ax.bar(
                    labels, rates, bottom=base, label=outcome.capitalize(), color=color
                )
                base = [a + b for a, b in zip(base, rates)]
            ax.set_ylabel("Mean daily fraction")
            ax.set_ylim(0, 1.18)
            ax.tick_params(axis="x", labelsize=8)
            ax.legend(ncols=3, loc="upper center")
            fig.savefig(path)
        plot_wait_tails()
        plot_wait_distribution()
        plot_duration_groups()
        plot_tradeoff()
        plot_fitness()
    with (folder / "comparison.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(
            stream, fieldnames=["condition", "dimension", "metric", *policies]
        )
        writer.writeheader()
        writer.writerows(summaries)
    with (folder / "daily_summary.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=distributions[0].keys())
        writer.writeheader()
        writer.writerows(distributions)
