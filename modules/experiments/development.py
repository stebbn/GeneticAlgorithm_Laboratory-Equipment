"""Small matched development panel for preparation, uncertainty and search diagnostics."""

from dataclasses import replace
from uuid import uuid4

from modules.config import DEFAULT_GA, RESULTS
from modules.scheduling.projection import POLICIES

from .exports import save_json, write_csv
from .sessions import replay
from .study import records


def main():
    folder = RESULTS / "research" / "development" / uuid4().hex
    folder.mkdir(parents=True)
    print(folder, flush=True)
    diagnostic = []
    results = []
    penalty = replace(
        DEFAULT_GA,
        wait_weight=0.405,
        starvation_weight=0.315,
        incomplete_weight=0.18,
        preparation_weight=0.10,
    )
    for name, mode, profile, config in (
        ("primary", "sequence", "balanced", DEFAULT_GA),
        ("none", "none", "balanced", DEFAULT_GA),
        ("fixed", "fixed", "balanced", DEFAULT_GA),
        ("overrun", "sequence", "original", DEFAULT_GA),
        ("penalty", "sequence", "balanced", penalty),
    ):
        policies = POLICIES if name != "penalty" else ("GA-Fair", "Random")
        for record in records(
            ("uniform", "mixed"),
            3,
            171,
            40,
            config,
            policies,
            preparation=mode,
            profile=profile,
        ):
            save_json(folder / f"{name}-{record['seed']}.json", record)
            for policy in policies:
                inspect = name == "primary" and policy == "GA-Fair"
                states = [] if inspect else None
                day = replay(record, policy, diagnostics=states)
                if inspect:
                    diagnostic.extend(dict(seed=day.seed, **row) for row in states)
                    day = replay(record, policy)
                results.append(
                    dict(
                        arm=name,
                        seed=day.seed,
                        workload=record["generator"]["pattern"],
                        offered_minutes=sum(day.actual.values()),
                        **day.metrics(),
                    )
                )
    write_csv(folder / "diagnostics.csv", diagnostic[0].keys(), diagnostic)
    write_csv(folder / "development.csv", results[0].keys(), results)


if __name__ == "__main__":
    main()
