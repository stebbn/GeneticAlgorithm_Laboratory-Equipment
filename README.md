# Genetic Algorithm-Based Scheduling of University Laboratory Equipment Reservations

CSC 171 research prototype for a laboratory that publishes one static daily timetable. It compares standard first-come, first-served (FCFS), buffered FCFS, and a permutation genetic algorithm (GA) trained on simulated disruptions. All request data and probabilities are synthetic.

## Run the project

Use Python 3.11 or later. From the project directory, run the commands below in PowerShell. On Linux or macOS, replace `./.venv/Scripts/python` with `./.venv/bin/python`.

```powershell
python -m venv .venv
./.venv/Scripts/python -m pip install -r requirements.txt
./.venv/Scripts/python -m unittest discover -s tests -v
./.venv/Scripts/python main.py --mode quick
./.venv/Scripts/python main.py --mode comprehensive
```

Quick mode runs nine matched trials across three volumes (20, 40, and 60 requests) and three disruption levels with limited capacity. It uses 10 chromosomes, 8 generations, 12 training scenarios, and 60 independent test scenarios per trial. Comprehensive mode adds expanded capacity and defaults to three independent repetitions per condition (54 matched trials), 30 chromosomes, 50 generations, 40 training scenarios, and 200 test scenarios. Both modes start from seed 171. Each trial has separate reproducible seeds for the dataset, training scenarios, test scenarios, and GA. Scheduling times will vary with the machine and workload.

```powershell
./.venv/Scripts/python main.py --mode comprehensive --seed 172 --repetitions 2 --test-runs 300 --alpha 0.15 --beta 0.45 --gamma 0.15 --delta 0.25 --output results/sensitivity
./.venv/Scripts/python main.py --help
```

Edit `CAPACITIES` and `DISRUPTIONS` in `modules/config.py` to configure machine counts and synthetic probability ranges. The benchmark uses uniform academic deadlines from minute 90 through 480. Call `generate_requests` with a custom `deadline_range`, `show_range`, or `overrun_range` for other distributions' bounds. Request volume is the first argument to this function. Set VOLUMES in modules/config.py to change the benchmark grid.

## Desktop workflow

Launch `python main.py` with the project dependencies installed. The Data tab opens with a synthetic dataset. Edit cells directly in the reservation table, enter machine counts and lab hours, or open a CSV. Use Delete beside a request to remove it and Add row at the bottom to create one. Generate replaces the table rows using the request count and seed.

Choose Custom dataset in Run to compare all three schedulers on your edited requests. Quick and Comprehensive use generated datasets and preset capacities. Select a correctness-test group to inspect individual pass/fail outcomes. A run captures the current inputs when you press Run.

In Results, choose a table, chart, or test log. Trial folders use zero-based trial numbers matching trials.csv. The summary charts aggregate all trials, and the Gantt and fitness plots show trial 000. Select Export results, enter a folder name, and confirm its destination under results/. Export before closing the app to keep the session output.

Scheduling logic lives in `modules/scheduling/`, benchmark and reporting code in `modules/experiments/`, and desktop views in `modules/gui/`. Shared settings are in `modules/config.py`, and automated checks are in `tests/`. See [Research methodology](docs/research.md) for assumptions, metrics, and computational complexity.

## Generated files

Each mode writes to `results/<mode>/` by default.

- `demo_requests.csv` contains the 20-request synthetic demonstration dataset. The first trial in `trials.csv` records its seed. The `*_timetable.csv` files list assignments and minutes after opening. The `*_unscheduled.csv` files list requests beyond the plan's capacity.
- `comparison_mean.csv` and `comparison_std.csv` contain the overall comparison. Use `summary_by_condition.csv` to compare specific volumes, disruption levels, and capacities.
- `paired_differences.csv` contains one comparison per matched trial and metric. The absolute difference is method minus baseline, in percentage points for rates. Relative improvement uses the baseline as the denominator and is signed so positive means better. A zero baseline has no relative percentage. `paired_summary.csv` reports means, sample standard deviations, and observation counts for these paired values.
- `fcfs_gantt.png` and `ga_gantt.png` show first-trial planned bookings and request IDs. The GA plot also shows buffers when present.
- `ga_fitness.png` and `ga_fitness.csv` show the first trial's training fitness from initialization (generation 0) through the final generation. Consult the benchmark tables for performance on unseen scenarios.
- `performance_by_method.png`, `performance_by_request_volume.png`, and `performance_by_disruption.png` plot the test-trial means. Use the per-condition CSV to inspect patterns the aggregated plots can hide.
- `configuration.json` records the parameters of the run.

