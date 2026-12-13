# Laboratory queue scheduling study

The held-out experiment completed 30 independent simulated days per condition, 180 days and 1,080 policy replays. The balanced configuration used the supplied weights and a 120-minute threshold. Parameter selection preceded the held-out comparison. The observations below concern these synthetic distributions and the implemented closing rule.

## Research expectations

- **H1, mean wait versus FCFS.** GA-Fair reduced daily mean waiting in every condition. The largest reduction was 40.22 minutes in the targeted stress test (descriptive paired 95% bootstrap interval 37.50 to 42.93 minutes saved). Under low demand the reduction was 0.64 minutes (0.14 to 1.30).
- **H2, prolonged wait and long-job outcomes versus SPT.** GA-Fair improved mean long-job completion in five conditions and tied SPT under low demand. The excessive-wait fraction increased in all five of those conditions. Under high demand the increase was 6.21 percentage points (paired interval 5.08 to 7.25). The joint expectation was unsupported. A quadratic penalty can reward a reduction in extreme waits even when more students cross the threshold.
- **H3, revised evaluator versus GA-Wait.** Under uniform demand, mean daily maximum wait fell from 371.07 to 337.83 minutes and long-job completion rose from 33.23% to 37.54%. Mean wait increased from 87.35 to 89.23 minutes. This is a measurable trade-off. GA-Wait retains the original fixed-machine projection, so attribution exclusively to the weights would require a further comparison using the same decoder, for example GA-Fair with weights 1, 0, 0.
- **H4, benefit over Aging-SPT.** Under high demand GA-Fair saved 2.32 minutes per arrival (paired interval 1.75 to 2.91). The estimated excessive-wait reduction was 0.88 percentage points, with an interval spanning zero. Scheduling averaged 2.037 seconds per day versus 0.004 seconds. The study supplies a cost and service change, but establishes no laboratory-specific willingness to pay for it.
- **H5, genetic search versus Random.** Under high demand GA-Fair saved 0.45 minutes per arrival (paired interval 0.02 to 0.94). The excessive-wait difference was 0.04 percentage points (interval -0.75 to 0.83). Under mixed demand Random had slightly lower mean waiting. Genetic operators showed no consistent material advantage across endpoints. Under high demand Random took 1.809 seconds for scheduling plus 1.988 seconds for calibration per day.

## Held-out results

Each entry is an average of daily statistics. Long-job completion excludes days without an estimated duration above 90 minutes. Times measure policy execution on the study host and exclude Random calibration. Part of the run overlapped other validation work, so timing comparisons are descriptive.

| Condition | Policy | Mean wait (min) | Wait >120 min | Long completed | All completed | Scheduling s/day |
|---|---|---:|---:|---:|---:|---:|
| uniform | FCFS | 96.52 | 34.58% | 45.53% | 53.33% | 0.0012 |
| uniform | SPT | 86.93 | 25.08% | 28.89% | 57.67% | 0.0013 |
| uniform | Aging-SPT | 90.38 | 29.75% | 37.16% | 56.00% | 0.0013 |
| uniform | GA-Wait | 87.35 | 25.75% | 33.23% | 57.42% | 0.3415 |
| uniform | GA-Fair | 89.23 | 28.67% | 37.54% | 56.17% | 0.6732 |
| uniform | Random | 89.29 | 28.83% | 36.75% | 56.33% | 0.4668 |
| high | FCFS | 156.86 | 56.62% | 25.92% | 31.75% | 0.0042 |
| high | SPT | 139.93 | 42.29% | 8.20% | 39.33% | 0.0041 |
| high | Aging-SPT | 145.90 | 49.38% | 13.23% | 36.50% | 0.0043 |
| high | GA-Wait | 140.24 | 42.33% | 9.28% | 38.79% | 0.6436 |
| high | GA-Fair | 143.57 | 48.50% | 12.97% | 37.62% | 2.0371 |
| high | Random | 144.03 | 48.46% | 12.60% | 37.54% | 1.8086 |
| mixed | FCFS | 89.53 | 30.83% | 47.89% | 58.33% | 0.0011 |
| mixed | SPT | 78.18 | 22.17% | 41.14% | 61.58% | 0.0010 |
| mixed | Aging-SPT | 79.36 | 23.50% | 42.33% | 61.08% | 0.0010 |
| mixed | GA-Wait | 78.56 | 22.17% | 41.81% | 61.42% | 0.1334 |
| mixed | GA-Fair | 78.82 | 23.25% | 43.00% | 60.92% | 0.2423 |
| mixed | Random | 78.59 | 22.92% | 42.69% | 61.00% | 0.1721 |
| stress | FCFS | 219.27 | 65.42% | 71.17% | 53.08% | 0.0012 |
| stress | SPT | 173.00 | 41.83% | 52.17% | 68.75% | 0.0012 |
| stress | Aging-SPT | 181.35 | 46.92% | 57.17% | 65.75% | 0.0012 |
| stress | GA-Wait | 173.15 | 41.50% | 53.50% | 68.33% | 0.1657 |
| stress | GA-Fair | 179.05 | 47.00% | 57.17% | 65.83% | 0.4416 |
| stress | Random | 180.01 | 48.00% | 56.83% | 66.33% | 0.3856 |
| uncertain | FCFS | 111.65 | 40.50% | 35.60% | 43.50% | 0.0010 |
| uncertain | SPT | 101.12 | 31.00% | 19.65% | 49.42% | 0.0011 |
| uncertain | Aging-SPT | 104.38 | 36.08% | 27.67% | 46.25% | 0.0010 |
| uncertain | GA-Wait | 101.29 | 31.17% | 24.74% | 49.58% | 0.1361 |
| uncertain | GA-Fair | 102.67 | 33.92% | 27.50% | 48.08% | 0.2752 |
| uncertain | Random | 102.66 | 34.08% | 25.80% | 48.25% | 0.2022 |
| low | FCFS | 21.45 | 3.00% | 66.67% | 80.33% | 0.0002 |
| low | SPT | 20.81 | 3.67% | 66.67% | 80.33% | 0.0002 |
| low | Aging-SPT | 21.10 | 3.00% | 66.67% | 80.33% | 0.0002 |
| low | GA-Wait | 20.81 | 3.67% | 66.67% | 80.33% | 0.0034 |
| low | GA-Fair | 20.81 | 3.67% | 66.67% | 80.33% | 0.0034 |
| low | Random | 20.81 | 3.67% | 66.67% | 80.33% | 0.0008 |

## Parameter sensitivity

Three independent mixed-workload development days were replayed under nine configurations (27 matched day/configuration combinations). The four weight settings below hold the threshold, aging constant and workloads fixed. Increasing the penalty weight did not monotonically improve long-job completion or the percentage crossing the threshold. The remaining configurations vary the threshold or aging constant. Compare threshold sweeps with care because the definition of the measured event changes with the threshold.

| Condition | Policy | Mean wait (min) | Wait >120 min | Long completed | All completed | Scheduling s/day |
|---|---|---:|---:|---:|---:|---:|
| mixed efficiency | GA-Fair | 86.72 | 25.00% | 38.52% | 62.50% | 0.8590 |
| mixed balanced | GA-Fair | 87.88 | 28.33% | 42.12% | 63.33% | 0.9044 |
| mixed fairness | GA-Fair | 88.88 | 29.17% | 40.61% | 62.50% | 0.6942 |
| mixed strong | GA-Fair | 88.16 | 28.33% | 40.61% | 62.50% | 0.6195 |

## Reproduction and interpretation

Run `python -m modules.experiments.study full` for the primary experiment and `python -m modules.experiments.study sensitivity --scenarios mixed --days 3` for the development experiment. The original primary output directory is `docs/results/research/runs/385aeda343114750aafda7bc34479d77`. The development directory is `docs/results/research/runs/9de62b0158214cfeb71ee8f35ec775cd`. New runs have distinct identifiers. The per-day records include the frozen inputs for exact service replay.

For the methodology section, specify information available at dispatch, the estimated-fit closing rule, all-arrival censoring, duration bands and paired day-level inference. Report primary endpoints first, followed by completion and duration-specific outcomes. Treat the stress generator separately from ordinary workloads. None of these results validates a campus service standard or proves indefinite starvation. No multiplicity-adjusted hypothesis testing was conducted. The uncertain-duration condition evaluates policies under uncertainty. It does not isolate the value of 12 Monte Carlo samples against a deterministic optimizer.
