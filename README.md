# Genetic algorithm scheduling for a live laboratory queue

This desktop simulator studies how long students wait for shared equipment and how many finish before the lab closes. A check-in specifies equipment and estimated use in minutes. Each policy sees only arrived students and observable machine occupancy.

## Start the desktop app

Use Python 3.11 or later. From this directory on Windows:

```powershell
python -m venv .venv
./.venv/Scripts/python -m pip install -r requirements.txt
./.venv/Scripts/python main.py
```

On Linux or macOS use `.venv/bin/python`. Run the test suite with `python -m unittest discover -s tests -v` in the project environment.

## Live queue and matched replay

Choose **New day** with a seed, hours, enabled machines and an optional random arrival count. **Join queue** sends the same manual check-in to all six policies. **Compare live** stacks their timelines on a common clock. Scroll down to see every policy. Request IDs and bar underlines identify the same student across charts. The legend distinguishes actual service and provisional assignments. Play, pause, speed and next event control every timeline together. The detail and request-log views show the GA-Fair day.

**Experiments** compares a completed current or saved day, generates matched days using the live lab settings, or runs the six-condition controlled study. **Results** opens and exports runs under `docs/results/research/runs`. Sessions store actual service minutes and same-minute dispatch boundaries for replay. Version 2 queue sessions retain the recorded arrivals and service realizations. New comparisons use the current policy definitions. Earlier unversioned sessions replay with their original deadline-based GA, FCFS and EDF.

## Scheduling and measurement

The two primary endpoints are daily mean waiting time in minutes and the fraction of all arrivals whose wait strictly exceeds the threshold. Wait ends at actual start or, for never-started requests, at closing. This closing-censored value measures delay within operating hours. A student starting exactly at the threshold has zero excess wait. Completion includes jobs finishing exactly at closing. An unfinished job has started and occupied equipment. The utilization numerator includes that service through closing.

FCFS orders by arrival and request ID. SPT orders by estimate with FCFS ties. Aging-SPT minimizes estimated duration divided by (1 + current age / aging constant), using the same ties. Age is the current minute minus the arrival minute. All use the shared non-delay decoder, which can skip incompatible requests and requires the estimate to fit before closing. Short jobs arriving just before release can change the queue. Jobs already running keep their machine.

GA-Wait preserves the original saved-wait score and its completion tie-break. GA-Fair maximizes the negative of a weighted cost. For each sampled scenario, W is mean final wait divided by the operating period H, S is the mean of (max(0, wait - threshold) / max(1, H - threshold)) squared, and I is the fraction failing to finish. GA-Fair averages 0.45 W + 0.35 S + 0.20 I over scenarios. A request already waiting 110 minutes that waits another 40 is scored at 150 minutes. Random uses the same scoring code. The GA starts with FCFS, SPT, Aging-SPT and random permutations, and uses tournament selection, order crossover, swap mutation and elitism. The queue defaults are population 10, eight generations and 12 samples.

Each decision reuses request-specific samples and caches permutation scores. For an occupied machine, the optimizer knows the request, start and elapsed time. It samples the service distribution conditional on still being busy. Future arrivals and actual service times stay in the simulator. The optimizer searches jobs individually feasible under estimated availability. Remaining requests contribute waiting through closing and incompletion to the fair score. GA-Wait retains the historical fixed-machine projection. GA-Fair and Random simulate compatible machine availability in each sample. A comparison to GA-Wait therefore measures the revised evaluator as a whole.

Random first measures the number of distinct permutations evaluated by a GA on its own current queue, then spends that budget on seeded and random permutations. Its calibration time is exported separately. Add calibration to scheduling seconds to measure online deployment cost. Different policies can reach different states and budgets. Timing varies with hardware and concurrent processes.

## Experiment speed

The desktop app uses up to six worker processes for batches of six or more days. Each worker replays a full day. The progress bar counts days collected in input order, so a busy day can delay the next update. The CLI runs sequentially for timing comparisons. Check the worker count in protocol.json when comparing execution times.

For a short demonstration, set Days per condition to 1 and run all six scenarios. The default of 30 gives 180 days for the full comparison.

## Run the experiments

From the project root in the Python environment used to launch the app:

```powershell
python -m modules.experiments.study quick
python -m modules.experiments.study full
python -m modules.experiments.study sensitivity --scenarios mixed --days 3
python -m modules.experiments.study --help
```

Quick runs two matched days per condition. Full runs 30 independent days in each of six conditions. The study uses an eight-hour day, two printers, one microscope and one workstation. Uniform, mixed-duration and uncertain workloads each have 40 arrivals. High demand doubles that count and low demand quarters it. The stress test releases the long group at opening and continues with short arrivals. It is a targeted test of postponement. Users can set the arrival count and horizon (hence the average arrival rate), capacity, duration range, short fraction, overrun probability and magnitude, search budget, policies and seed. Each policy receives identical realized service on its replay. Scenario E increases both overrun probability and magnitude.

The primary comparison fixes the requested balanced weights before evaluating held-out seeds beginning at 1000000. Development starts at 171. Sensitivity replays the same development days for four weight combinations, thresholds 60, 90, 120 and 180, and aging constants 30, 60 and 120. Each alternative changes one parameter family. Only distinct seeds count as independent days. Weights and the 120-minute threshold are experimental assumptions. For historical sessions shorter than 121 minutes the implicit threshold is H-1. An explicitly specified threshold must be below H.

## Results and methodology

Each run gets a new directory in `docs/results/research/runs`. Per-day folders store replayable session JSON and policy events. Additive queue-session fields preserve duration bounds and evaluator settings. Protocol version 3 identifies revised research outputs.

| Output | Contents |
|---|---|
| requests.csv, service_outcomes.csv | Observed arrivals, service status, closing-censored waits, excess, duration group and minutes actually spent on a machine |
| policy_metrics.csv, daily_summary.csv | Per-day efficiency, fairness, completion and timing, plus across-day means, medians, sample SD and available-day counts |
| comparison.csv | A policy-by-metric comparison for each condition |
| duration_groups.csv | Per-day short (<45), medium (45 through 90), and long (>90) results by estimated duration. Empty groups have a zero count and blank estimates |
| paired_differences.csv, wait_intervals.csv | Daily GA-Fair-minus-baseline contrasts and relative percentages where defined. The intervals file covers both primary endpoints |
| decisions.csv | Timing, calibration, cache hits, unique evaluations, seeded improvement, initial and final fitness, and best fitness by generation |
| PNG figures | Mean waiting, outcomes, excessive-wait rate, waiting distribution, P95 and maximum, duration-band waits, completion and never-started rates, decision runtime, fitness progression and efficiency/fairness scatter |

For the paper, describe finite-horizon starvation risk through prolonged delay and failure to start. Report both endpoints and completion together. The long-minus-short waiting gap can shrink when short jobs are delayed. Present both groups' waits and completion rates alongside this gap. Distribution plots pool requests for visualization. Statistical comparisons use independent days, with equal weight per day, stratified by workload. Primary intervals are descriptive paired percentile bootstraps (2,000 draws, seed 171). A single day has no interval. No formal hypothesis tests or multiplicity-adjusted significance claims are made. Distinguish changes in extreme delay from changes in the fraction over threshold. Report deployment time including Random's calibration and identify a practical time or service target before drawing conclusions about cost-effectiveness.

The demand model is synthetic. Each job needs one compatible machine and runs nonpreemptively. There is no carryover or observation beyond closing. These choices limit conclusions about indefinite starvation and actual university populations.

## Reading the project

Start with one decision. A microscope becomes available at minute 90. A 40-minute request has waited since opening. Two 20-minute requests arrive at minute 90. FCFS chooses the older student. SPT chooses a shorter job. Aging-SPT gives the older job a priority of 40 / (1 + 90 / 60) = 16, so it goes first. Run this example in [the ordering test](tests/test_algorithms.py).

1. [LiveDay](modules/scheduling/live_day.py) receives arrivals and releases machines. Its preview passes observable information to the [scheduler](modules/scheduling/scheduler.py).
2. The scheduler picks a file in [algorithms](modules/algorithms). Read fcfs.py, spt.py and aging_spt.py for the three sorting rules. Each returns requests in priority order. The search policies return request IDs so a chromosome can serve as a cache key.
3. Compare [GA-Fair](modules/algorithms/ga_fair.py) with [GA-Wait](modules/algorithms/ga_wait.py). Both use [evolution](modules/algorithms/genetic/evolution.py) for selection, crossover, mutation and elitism. Random search uses the GA-Fair score and measures the GA budget on its current queue. EDF serves older deadline-based sessions.
4. [Dispatch](modules/scheduling/dispatch.py) assigns compatible machines. LiveDay starts only the jobs due now. The next arrival or completion triggers a fresh decision.
5. [Comparison](modules/experiments/comparison.py) replays saved sessions and collects daily metrics. The GUI workspace coordinates the four tab modules and runs comparisons in a worker.

See [the study results](docs/STUDY_RESULTS.md) for the 180-day comparison and the [project status report](docs/PROJECT_STATUS_REPORT.md) for the implementation overview.
