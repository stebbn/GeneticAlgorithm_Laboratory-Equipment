# Version 2 | Does genetic search improve a laboratory queue with preparation time?

GA-Fair reduced average waiting relative to both aging heuristics. Its advantage over equally budgeted Random Search was small and inconsistent. SPT gave the lowest overall mean waiting and excessive-wait incidence. Setup-Aging gave the lowest mean excess wait. Choosing between these outcomes requires a service priority.

## Design and evidence

This is a controlled evaluation of existing techniques. Dynamic rescheduling and genetic approaches to sequence-dependent parallel scheduling have established precedents. The laboratory objective, workload and implementation here are synthetic. [Ouelhadj and Petrovic, 2009](https://researchportal.port.ac.uk/en/publications/survey-of-dynamic-scheduling-in-manufacturing-systems/) | [Vallada and Ruiz, 2011](https://riunet.upv.es/server/api/core/bitstreams/8839d07d-828a-4edc-bb5d-bc5192d8184a/content)

An institutional example asks users finishing early to check the schedule and notify the next user. Immediate automated dispatch, the probability of an early return and its duration are modeling assumptions. [NTNU Center for Advanced Microscopy terms](https://www.ntnu.edu/nv/cam/terms)

The simulated day lasts 480 minutes. Two microscopes and one centrifuge each need two minutes of fixed preparation per request. One spectrophotometer retains its previous mode. The model assigns UV and Visible with equal probability on an independent random stream. Preparation takes two minutes plus two on a mode change, including the first use from default. The fixed control uses three minutes, the expected cost under independent random ordering after the first use. The optional reset model returns to default after one occupied reset minute. These are illustrative labels and costs without site measurements.

Every policy visits free machines by release time and ID, taking its highest priority compatible request whose preparation, estimate and required reset fit by closing. Setup-Aging divides preparation plus estimated duration by one plus age divided by 60. Ties use arrival and ID. Decisions commit immediately, with no intentional idling or preemption. Waiting ends when productive service starts, including preparation. Never-started requests wait through closing. A service ending exactly at closing counts as complete. Actual occupation includes preparation, productive use and reset clipped at closing.

## Optimization and information

A chromosome orders one equipment queue. A type has its own machines with no shared staff, resource limits across types or precedence links. Each group contributes to the global objective with the same total waiting-request count N, period H and total machine count M. The contribution per sample is 0.45 times total wait divided by NH, plus 0.35 times the sum of squared excesses above 120 divided by N(H-120), plus 0.20 times incomplete count divided by N. Summing contributions recovers the global score. The optional preparation term divides total setup minutes by MH and uses weights 0.405, 0.315, 0.18 and 0.10.

For group sizes 4, 3 and 2, the 362,880 global orders collapse to 288 combinations of within-type orders, eliminating 1,260 equivalent interleavings per combination. Independent exhaustive minimization would score 24 + 6 + 2 = 32 group candidates. Multiple machines within a type still interact. Even distinct group orders can yield identical schedules through closing-time exclusions.

Each decision reuses 12 request-specific service samples. Running durations are conditioned on elapsed productive time. Current free machines, known configurations and priority order determine all immediate assignments before any sampled job can finish. Later simulated release events select the first estimated-fit job in the remaining order. The real simulator executes only current assignments and replans at events. This restriction precludes claims of global optimality with intentional idling or future knowledge.

Both search methods start with FCFS, SPT, Aging-SPT and setup-aware aging orders. GA uses population 10, tournament size three, order crossover probability 0.8, swap mutation probability 0.1 and one elite. Stagnant generations admit a random unseen order. Both methods stop at 80 distinct orders per contested group or the permutation count, whichever comes first. Cached repetitions cost no evaluations. Searches are skipped where at most one choice can dispatch now. The two policies can reach different states and therefore different daily totals.

## Development evidence

Three uniform and three mixed days used seeds 171-173 and 200171-200173. The preparation arms share all requests and realized durations. The uncertainty ablation holds arrivals, estimates and late draws fixed. Values below are GA-Fair daily averages.

| Arm | Productive demand (min) | Setup (min) | Mean wait | Over 120 min | Completion |
|---|---:|---:|---:|---:|---:|
| none | 2658.5 | 0.00 | 73.04 | 18.33% | 62.08% |
| fixed | 2658.5 | 55.67 | 78.09 | 22.08% | 59.17% |
| primary | 2658.5 | 55.33 | 78.21 | 22.92% | 59.17% |
| penalty | 2658.5 | 55.33 | 78.21 | 22.92% | 59.17% |
| overrun | 2783.0 | 54.67 | 81.73 | 23.33% | 58.75% |

Primary denotes persistent configuration with bidirectional service uncertainty. The penalty arm adds the normalized preparation term. Similar average preparation in the fixed and persistent arms suggests that much of the difference against zero setup arose from additional occupancy. The penalty gave no change in the displayed waiting or completion means. The original three weights were retained before held-out evaluation. With 20% early, 50% normal and 30% late service, offered productive load was 2,658.5 / 1,920 = 138.5% of nominal machine capacity versus 145.0% with only 30% overruns. Mean demand changed alongside uncertainty. These six exploratory days give limited evidence about other workloads.

### Search diagnostics

On 67 observable states along GA-Fair's development trajectories, exhaustive enumeration up to six jobs found 1,709 distinct sampled schedules among 5,006 candidate orders, counting distinct schedules within each decision. Alternative orders collapsed in 17 states. In 53 states the entire permutation space fit the budget. The diagnostic oracle never supplied a live decision.

| Candidate source | Reached projected minimum | Mean cost above minimum |
|---|---:|---:|
| Best seed | 51/67 | 0.00077248 |
| GA, budget 20 | 60/67 | 0.00006776 |
| GA, budget 80 | 66/67 | 0.00000183 |
| Random, budget 80 | 62/67 | 0.00002228 |

GA improved the best seed in 16 states. Of 487 distinct offspring, 10 improved the incumbent. GA beat Random on four states and tied on 63. Budget 80 helped on some small queues, but the typical projected gap was small. States within a day are correlated. This diagnostic measures the sampled objective under a restricted continuation rule. Later arrivals can erase a projected gain.

## Held-out study

Six conditions used 30 independent matched days each, totaling 180 days and 1,080 policy-day records. The sample size was chosen for feasibility. Starting seeds are 2,000,000 plus 100,000 times the zero-based workload index. Uniform, mixed, stress and uncertain days have 40 requests, high demand 80 and low demand 10. Estimates span 30-105 minutes. Mixed uses short and long extremes. Stress deliberately puts long jobs first. Ordinary early and late fractions are 10-40%, with late fractions raised to 20-85% in uncertain days. Realizations round upward to whole minutes. The 120-minute threshold is experimental.

Each row averages daily outcomes. Long completion uses estimates above 90 minutes and excludes days without long requests. Computation uses six concurrent workers on one host.

| Policy | Mean wait | Over 120 min | Mean excess | Long completion | Completion | Setup min | Evaluations/day | Seconds/day |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FCFS | 114.95 | 38.39% | 45.50 | 54.73% | 54.47% | 47.00 | 0.0 | 0.0060 |
| SPT | 99.67 | 27.28% | 43.69 | 39.26% | 60.49% | 53.73 | 0.0 | 0.0058 |
| Aging-SPT | 103.78 | 31.62% | 39.31 | 44.77% | 58.58% | 51.60 | 0.0 | 0.0057 |
| Setup-Aging | 104.06 | 31.93% | 39.22 | 45.04% | 58.46% | 50.93 | 0.0 | 0.0066 |
| GA-Fair | 102.16 | 30.78% | 41.03 | 44.16% | 59.32% | 51.57 | 720.4 | 0.2260 |
| Random | 102.35 | 31.09% | 41.03 | 44.06% | 59.29% | 51.72 | 719.8 | 0.0817 |

GA-Fair saved 1.90 minutes per arrival relative to Setup-Aging, with 1.15 percentage points fewer prolonged waits. Setup-Aging achieved slightly higher long completion and lower excess severity. Relative to SPT, GA-Fair increased mean waiting by 2.49 minutes and prolonged waiting by 3.50 points while increasing long completion by 4.90 points. The squared penalty can reduce the severity of the longest waits while more students cross the threshold.

Relative to Random, GA-Fair saved about 11 seconds per arrival on average while taking about 2.8 times the scheduling time. Random had slightly lower mean waiting on uniform days. The projected gains translated into a small average realized difference with no consistent advantage in every workload. Timing is descriptive and hardware dependent. These observations give little motivation for adding more complex operators.

### Paired primary endpoints

Changes below are GA-Fair minus comparator, with descriptive 95% paired percentile bootstrap intervals from 2,000 day-level resamples (seed 171). Negative differences favor GA-Fair. Rates are in percentage points. No multiplicity-adjusted formal tests were performed.

| Workload | Comparator | Mean wait difference (min) | Excessive-wait difference (points) |
|---|---|---:|---:|
| uniform | FCFS | -7.42 [-9.19, -5.82] | -6.08 [-7.67, -4.50] |
| uniform | SPT | +1.79 [+0.93, +2.67] | +3.42 [+2.17, +4.67] |
| uniform | Aging-SPT | -1.61 [-2.52, -0.61] | -0.75 [-2.25, +0.67] |
| uniform | Setup-Aging | -1.67 [-2.56, -0.68] | -0.83 [-2.25, +0.42] |
| uniform | Random | +0.19 [-0.02, +0.43] | +0.08 [-0.25, +0.42] |
| high | FCFS | -12.10 [-13.55, -10.65] | -8.79 [-10.13, -7.42] |
| high | SPT | +3.08 [+2.53, +3.67] | +5.42 [+4.33, +6.46] |
| high | Aging-SPT | -2.55 [-3.06, -2.05] | -2.42 [-3.33, -1.54] |
| high | Setup-Aging | -2.82 [-3.35, -2.28] | -2.71 [-3.62, -1.79] |
| high | Random | -0.08 [-0.44, +0.27] | +0.17 [-0.37, +0.71] |
| mixed | FCFS | -12.22 [-14.57, -9.96] | -8.75 [-10.84, -6.58] |
| mixed | SPT | +1.77 [+0.85, +2.76] | +2.83 [+1.50, +4.17] |
| mixed | Aging-SPT | +0.03 [-0.50, +0.61] | +1.50 [+0.67, +2.33] |
| mixed | Setup-Aging | -0.47 [-1.26, +0.26] | +0.83 [-0.33, +1.83] |
| mixed | Random | -0.10 [-0.16, -0.04] | +0.25 [-0.08, +0.59] |
| stress | FCFS | -37.33 [-40.02, -34.44] | -19.00 [-21.25, -16.67] |
| stress | SPT | +6.19 [+4.53, +7.80] | +5.33 [+3.92, +6.58] |
| stress | Aging-SPT | -3.96 [-5.29, -2.63] | -3.92 [-5.33, -2.42] |
| stress | Setup-Aging | -4.72 [-6.15, -3.22] | -4.58 [-6.50, -2.75] |
| stress | Random | -0.78 [-2.47, +0.92] | -2.00 [-3.50, -0.50] |
| uncertain | FCFS | -7.46 [-9.23, -5.78] | -4.67 [-6.75, -2.58] |
| uncertain | SPT | +2.06 [+1.05, +3.04] | +3.33 [+2.17, +4.67] |
| uncertain | Aging-SPT | -1.76 [-2.64, -0.86] | -0.42 [-2.00, +1.33] |
| uncertain | Setup-Aging | -1.88 [-2.73, -0.99] | -0.58 [-2.25, +1.00] |
| uncertain | Random | -0.34 [-0.72, -0.06] | -0.33 [-0.92, +0.08] |
| low | FCFS | -0.22 [-1.13, +0.36] | +1.67 [+0.00, +3.33] |
| low | SPT | +0.05 [-0.12, +0.28] | +0.67 [+0.00, +1.67] |
| low | Aging-SPT | +0.17 [-0.05, +0.45] | +1.00 [+0.00, +2.33] |
| low | Setup-Aging | +0.17 [-0.05, +0.44] | +1.00 [+0.00, +2.00] |
| low | Random | +0.00 [+0.00, +0.00] | +0.00 [+0.00, +0.00] |

## Interpretation and reproducibility

Report the trade-off between incidence, severity, long service and runtime. The results concern finite-day starvation risk. The model omits shared technicians, cross-equipment precedence and carryover. Separate equipment optimization depends on those assumptions. Real scheduling recommendations require local setup and service measurements and an agreed value for delay reduction.

[Download the complete primary run](v2/primary_run.zip) (5.8 MB). The archive contains the original protocol, nine CSV tables, 62 figures and 180 simulated days with session files and policy event logs. Extract it and open the folder `de3147901c324442ab3949038e821693` in the Results tab. Pair policies by `session_id` and requests by `session_id` plus `request_id`.

The [method and commands](../README.md) describe how to reproduce the study. The original protocol does not record the generating Git revision. The [historical report](v1/STUDY_RESULTS.md) and development run `e7937992a29d45e1a7f537c9eac04212` are separate from the primary run.

[All workload means](v2/comparison.csv) | [Paired intervals](v2/wait_intervals.csv) | [Search diagnostics](v2/diagnostics.csv) | [Development outcomes](v2/development.csv)
