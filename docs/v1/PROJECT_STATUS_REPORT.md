# Laboratory equipment queue scheduling — project status report

**12 December 2026 · CSC 171, Introduction to Artificial Intelligence**

The Python/Tkinter simulator is operational, and its primary synthetic study is complete. Across six workloads, the fairness-aware genetic algorithm (GA-Fair) reduced average waiting relative to first-come, first-served (FCFS). Its clearest benefit relative to shortest processing time (SPT) was that more long requests finished. In five workloads that gain came with a higher fraction of students waiting over two hours. Under low demand, GA-Fair and SPT had identical mean waiting and overall completion.

## Current output

The latest saved run replayed **one uniform day with 40 arrivals**. GA-Fair averaged 97.18 minutes of waiting, compared with 99.98 for FCFS and 94.38 for SPT. GA-Fair and SPT each had nine students wait over 120 minutes. GA-Fair completed 21 requests, including four of eight long requests. SPT completed 22, including three long requests. This run verifies the end-to-end output and illustrates why an overall completion rate can conceal a difference for long jobs. [Latest comparison](../results/research/runs/69eefbe55ada497d83bab163fa25d81e/comparison.csv)

The **held-out study** provides the basis for comparing policies. It contains 30 independent days in each of six conditions, 180 days total and 1,080 policy-day records. All six policies replayed identical arrivals, equipment and realized durations within each day. Waiting runs from arrival to actual start, or to closing for a request that never starts. “Excessive” means strictly more than 120 minutes. “Long” means an estimated duration above 90 minutes. [Primary comparison](../results/research/runs/385aeda343114750aafda7bc34479d77/comparison.csv)

### What changed under high demand

| Policy | Mean wait (min) | Wait over 120 min | Long requests completed | All requests completed | Scheduling seconds/day |
|---|---:|---:|---:|---:|---:|
| FCFS | 156.86 | 56.62% | 25.92% | 31.75% | 0.004 |
| SPT | 139.93 | 42.29% | 8.20% | 39.33% | 0.004 |
| Aging-SPT | 145.90 | 49.38% | 13.23% | 36.50% | 0.004 |
| GA-Wait | 140.24 | 42.33% | 9.28% | 38.79% | 0.644 |
| GA-Fair | 143.57 | 48.50% | 12.97% | 37.62% | 2.037 |
| Random search | 144.03 | 48.46% | 12.60% | 37.54% | 1.809 |

Compared with SPT, GA-Fair increased long-request completion by **4.77 percentage points**. Average wait rose by **3.64 minutes**, and the share waiting over two hours rose by **6.21 percentage points** (descriptive 95% paired bootstrap interval, 5.08 to 7.25). GA-Fair penalizes the *size* of excess waits quadratically. Shortening one extreme delay can improve that objective even when several other students cross the threshold. [Paired intervals](../results/research/runs/385aeda343114750aafda7bc34479d77/wait_intervals.csv)

Compared with Aging-SPT, GA-Fair saved 2.32 minutes per arrival under high demand, while Aging-SPT completed a slightly larger share of long requests. Random search produced similar service outcomes and consumed another 1.988 seconds per day calibrating its search budget beyond the time in the table. The evidence establishes a trade-off. Choosing a policy for a laboratory would require a stated priority among mean wait, prolonged wait and completion. [Six-condition findings and sensitivity results](STUDY_RESULTS.md)

## Implementation and verification

| Area | Current state |
|---|---|
| Desktop application | The Live Queue, Request Log, Experiments and Results tabs support live simulation, request inspection, background matched replay and result review. |
| Scheduling | Six policies share compatibility, nonpreemption and closing rules. GA-Fair evaluates projected final wait, quadratic excess wait and incompletion with weights 0.45, 0.35 and 0.20 over 12 Monte Carlo scenarios by default. |
| Research outputs | The held-out run contains replayable sessions and event logs, per-day and per-request CSVs, duration-group results, paired intervals and 56 PNG figures. |
| Sensitivity analysis | Three independent mixed-workload development days were replayed under nine settings. These are 27 day/configuration combinations drawn from three workloads. |
| Verification | All 18 automated tests passed when rerun for this report. They cover closing-time outcomes, aging, normalized fitness, chromosome validity, hidden inputs, matched replay and search budgets. |
| Repository | Current implementation and documentation include uncommitted changes and untracked files. Generated runs reside in the Git-ignored `docs/results/` directory. A fresh checkout alone will not reproduce this working-tree snapshot or include the measured output files. |

## Limits on the research conclusion

The workloads are synthetic, and the two-hour threshold is an experimental assumption. Waiting ends at closing, so the simulator measures finite-day delay and failure to start. It cannot establish indefinite starvation. GA-Wait and GA-Fair also differ in how they project machine availability, which limits attribution of their differences to fitness weights alone. Runtime was measured on one host, partly alongside other validation work. The evidence supports reporting workload-specific trade-offs and gives no consistent advantage to genetic search over budget-matched random search.

The application launches with `python main.py`. Run `python -m modules.experiments.study full` to generate a new primary study or `python -m unittest discover -s tests` to repeat verification. [Project setup and output guide](../../README.md)
