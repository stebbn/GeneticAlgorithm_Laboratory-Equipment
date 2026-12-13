# Laboratory equipment scheduling | Version 2

This desktop simulator studies how long students wait for shared equipment and how many finish before the lab closes. A check-in specifies equipment and estimated use in minutes. Each policy sees only arrived students and observable machine occupancy.

## Start the desktop app

Use Python 3.11 or later. From this directory on Windows:

```powershell
python -m venv .venv
./.venv/Scripts/python -m pip install -r requirements.txt
./.venv/Scripts/python main.py
```

On Linux or macOS use `.venv/bin/python`. Run the test suite with `python -m unittest discover -s tests -v` in the project environment.

## Using the simulator

Choose hours, machine counts and a preparation model in Live Queue, then start a new day. Use UV or Visible for a spectrophotometer request. The chart distinguishes preparation, productive use, reset, idle capacity, provisional plans and unfinished work. Request Log shows actual service and preparation separately. Experiments inherits preparation and equipment from the active day. Results opens run folders under `docs/results/research/runs`.

New days use FCFS, SPT, Aging-SPT, Setup-Aging, GA-Fair and Random. The default is two fixed-preparation microscopes, one persistent spectrophotometer and one fixed-preparation centrifuge. These are illustrative scheduling assumptions. Edit the minutes and modes in [preparation rules](modules/scheduling/preparation.py) and capacities in [configuration](modules/config.py). The CLI accepts `--preparation none|fixed|sequence|reset` and `--budget 80`. Each equipment group has a separate budget. The desktop distributes batches of six or more days across up to six processes.

## Reproduce the study

```powershell
python -m unittest discover -s tests
python -m modules.experiments.development
python -m modules.experiments.study quick --days 1
python -m modules.experiments.study full --seed 2000000 --workers 6
```

The development command uses six paired days for setup, uncertainty and penalty ablations and exhaustive diagnostics on queues up to six. The primary study uses 30 independent days per condition. The output folder for each invocation is unique. New queue sessions retain schema 2 with serialized preparation rules and configurations. New research runs use protocol schema 6. Replay requires a Version 2 session with preparation rules. Open archived tables and charts directly to inspect Version 1 results.

## Equipment returns

New live days and experiments default to balanced uncertainty. A 60-minute estimate can return early in 36–54 minutes, on time in 60, or late in 66–84 under ordinary bounds. One outcome draw selects the branch. The normal probability is the remainder after early and late probabilities. Durations round up to whole minutes with a minimum of one. Counts use the realized difference, so very short reductions can round to normal. These probabilities are synthetic assumptions.

| Profile | Early | Normal | Late |
|---|---:|---:|---:|
| original | 0% | 70% | 30% |
| balanced | 20% | 50% | 30% |
| symmetric | 25% | 50% | 25% |
| early-dominant | 40% | 40% | 20% |
| overrun-dominant | 10% | 40% | 50% |
| deterministic | 0% | 100% | 0% |

Select a preset in Experiments and edit the fractions if needed. CLI overrides are `--early-probability`, `--probability` (late), `--reduction MIN MAX` and `--magnitude MIN MAX`. Default early and ordinary late fractions are 0.10 to 0.40. The session stores each request's exact parameters and realized service. The optimizer uses the public parameters and elapsed time, conditioning on service still running. Early completion frees equipment immediately.


## Reading the code

1. [LiveDay](modules/scheduling/live_day.py) processes releases, arrivals and commitments. Only assignments due now start preparation.
2. [Group projection](modules/scheduling/projection.py) applies a common dispatch rule, shared service samples and globally normalized costs. [Setup-Aging](modules/algorithms/heuristics.py) includes current preparation in its priority.
3. [Budgeted search](modules/algorithms/search.py) scores distinct request orders. The same file contains tournament selection, order crossover, swap mutation and the generation loop. Exhaustive diagnostics run separately from production decisions.
4. [Comparison](modules/experiments/comparison.py) exports requests, service outcomes, decision statistics, policy metrics, duration groups, daily summaries, paired differences and bootstrap intervals. Timing includes the selected policy's search. Version 2 Random needs no GA calibration.

Read the [Version 2 study](docs/STUDY_RESULTS.md), download its [primary run](docs/v2/primary_run.zip), or browse the [Version 1 archive](docs/v1/STUDY_RESULTS.md). Newly generated sessions and runs stay local and Git-ignored.
