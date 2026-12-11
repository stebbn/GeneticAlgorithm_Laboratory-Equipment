import argparse
import os
import subprocess
import sys
from dataclasses import asdict, replace
from pathlib import Path

from modules.config import QUICK_GA, RESULTS, GAConfig, Weights


def main():
    if sys.prefix == sys.base_prefix:
        project = Path(__file__).resolve().parent
        interpreter = (
            project
            / ".venv"
            / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )
        if interpreter.is_file():
            raise SystemExit(
                subprocess.call(
                    [str(interpreter), str(project / "main.py"), *sys.argv[1:]]
                )
            )

    if len(sys.argv) == 1:
        from modules.gui.window import launch

        launch()
        return

    # cli stuff below

    parser = argparse.ArgumentParser(
        description="Benchmark static laboratory reservation schedules."
    )
    parser.add_argument("--mode", choices=("quick", "comprehensive"), default="quick")
    parser.add_argument("--seed", type=int, default=171)
    parser.add_argument("--repetitions", type=int)
    parser.add_argument("--test-runs", type=int)
    parser.add_argument("--output", type=Path)

    defaults = GAConfig()
    for key, value in asdict(defaults).items():
        parser.add_argument("--" + key.replace("_", "-"), type=type(value))
    for key, value in asdict(Weights()).items():
        parser.add_argument("--" + key, type=float, default=value)

    args = parser.parse_args()
    quick = args.mode == "quick"
    config = QUICK_GA if quick else defaults
    config = replace(
        config,
        **{
            key: getattr(args, key)
            for key in asdict(config)
            if getattr(args, key) is not None
        },
    )

    weights = Weights(args.alpha, args.beta, args.gamma, args.delta)
    repetitions = (
        args.repetitions if args.repetitions is not None else (1 if quick else 3)
    )
    testing_runs = (
        args.test_runs if args.test_runs is not None else (60 if quick else 200)
    )
    output = args.output or RESULTS / args.mode

    from modules.experiments.benchmark import run_benchmark

    comparison = run_benchmark(
        output, args.seed, repetitions, testing_runs, config, weights, quick=quick
    )

    print(comparison.to_string())


if __name__ == "__main__":
    main()
