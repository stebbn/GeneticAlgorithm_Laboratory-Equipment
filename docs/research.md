# Research methodology

The decoder takes a permutation of request IDs. It chooses the earliest available compatible machine, breaking availability ties by machine ID. If the job and its full buffer cannot finish within the operating day, the decoder skips it and tries the next request. Standard FCFS has no buffer. Buffered FCFS and the GA reserve `round(overrun_probability * estimated_duration * 0.25)` minutes of buffer.

Each simulated day samples attendance and overrun outcomes by request ID. An overrun adds a uniformly sampled 10–40% to the estimate. Attending jobs start at the later of their booked start or the machine's actual availability. A no-show leaves its slot unused. A job that would start at closing contributes no runtime. A job running at closing contributes only the productive minutes before closing and counts as incomplete. Finishing exactly at closing or at the academic deadline meets that limit.

A GA run uses one training scenario set for all chromosomes. The population starts with the FCFS order and random permutations. Elitism preserves the best training score across generations. Evaluation uses a separate scenario set shared by all three methods in the trial. Compare the GA with buffered FCFS to study the effect of ordering under a common buffer policy, and compare the two FCFS methods to study the effect of buffers.

## Fitness and metrics

Fitness is the mean across simulated days of `alpha * U + beta * D - gamma * W - delta * I`. Each weight defaults to 0.25.

| Term | Calculation and purpose |
| --- | --- |
| U | Productive minutes divided by total available machine minutes. Rewards use of equipment. Buffers carry no productive time of their own. |
| D | Sum of squared urgency for on-time completions divided by the sum of squared urgency for all attending requests. Rewards meeting deadlines, especially for urgent requests. |
| W | Total realized cascade delay divided by attending requests times operating minutes. Penalizes delays for jobs that start, including jobs cut short at closing. |
| I | Fraction of attending requests that remain incomplete. Includes requests that were unscheduled, blocked at closing, or unfinished at closing. |

Normalization puts these four terms on a unitless scale so the chosen weights control their relative influence. A ratio with a zero denominator is recorded as zero. Metric rates and per-day cascade means are averaged across testing days within each trial, giving each simulated day equal weight. The across-trial means and sample standard deviations give each matched trial equal weight. A condition with one trial has a blank standard deviation.

Deadline miss rate includes attending requests that finish late or fail to complete. Weighted tardiness sums minutes late times squared urgency for completed jobs only. Inspect tardiness together with deadline misses and completion, since finishing fewer jobs can reduce the tardiness sum. Cascade wait is measured among jobs that start. Overall completion uses all submissions, while attendance-adjusted completion uses attending requests. Execution time measures timetable generation, including GA search. Shared scenario generation, held-out evaluation, and plotting happen outside the timer.

## Complexity

Let *n* be the number of requests, *m* the machine count, *s* the number of simulated days, *p* the population size, *g* the number of generations, *k* the tournament size, and *c* the number of distinct scored chromosomes.

- FCFS sorting takes O(n log n) time. Decoding takes O(m + n log(m + 1)) time and O(n + m) space. Each accepted job replaces the earliest compatible machine's heap entry.
- Scenario generation takes O(sn) time and space. Simulation takes O(s(n + m)) time with O(s(n + m)) working space including attendance weights and per-machine vectors. NumPy processes the scenarios together while the decoder's machine order preserves the sequence of jobs.
- GA scoring takes O(c(m + n log(m + 1) + s(n + m))) time. Ranking and breeding take O((g + 1)p log p + gp(n + k)) time. Beyond simulator working space, the chromosome cache and population take O((c + p)n) space, and fitness history takes O(g).

## Assumptions and limitations

The simulator models one operating day at a time, assumes independent attendance and overrun draws across requests, and assigns one compatible machine per request. The static timetable does not include setup time, student availability windows, maintenance, walk-ins, or reassignment. The decoder considers earliest machine availability and does not optimize job start times independently. Results depend on the workload, disruption assumptions, objective weights, and GA search budget. The experiment estimates performance under the stated synthetic model. Its descriptive statistics do not establish statistical significance or university-wide effects.
