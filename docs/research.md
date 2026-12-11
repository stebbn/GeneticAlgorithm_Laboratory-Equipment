# Research methodology

The decoder takes a permutation of request IDs. It chooses the earliest available compatible machine, breaking availability ties by machine ID. If the job and its full buffer cannot finish within the operating day, the decoder skips it and tries the next request. Standard FCFS has no buffer. Buffered FCFS and the GA reserve `round(overrun_probability * estimated_duration * 0.25)` minutes of buffer.

Each simulated day samples attendance and overrun outcomes by request ID. An overrun adds a uniformly sampled 10–40% to the estimate. Attending jobs start at the later of their booked start or the machine's actual availability. A no-show leaves its slot unused. A job that would start at closing contributes no runtime. A job running at closing contributes only the productive minutes before closing and counts as incomplete. Finishing exactly at closing or at the academic deadline meets that limit.

A GA run uses one training scenario set for all chromosomes. The population starts with the FCFS order and random permutations. Elitism preserves the best training score across generations. Evaluation uses a separate scenario set shared by all three methods in the trial. Compare the GA with buffered FCFS to study the effect of ordering under a common buffer policy, and compare the two FCFS methods to study the effect of buffers.

Fitness is the mean across simulated days of `alpha * U + beta * D - gamma * W - delta * I`. Each weight defaults to 0.25.

| Term | Calculation and purpose |
| --- | --- |
| U | Productive minutes divided by total available machine minutes. Rewards use of equipment. Buffers carry no productive time of their own. |
| D | Sum of squared urgency for on-time completions divided by the sum of squared urgency for all attending requests. Rewards meeting deadlines, especially for urgent requests. |
| W | Total realized cascade delay divided by attending requests times operating minutes. Penalizes delays for jobs that start, including jobs cut short at closing. |
| I | Fraction of attending requests that remain incomplete. Includes requests that were unscheduled, blocked at closing, or unfinished at closing. |

Normalizationputs these four terms on a unitless scale so the chosen weights control their relative influence. A ratio with a zero denominator is recorded as zero. Metric rates and per-day cascade means are averaged across testing days within each trial, giving each simulated day equal weight. The across-trial means and sample standard deviations give each matched trial equal weight. A condition with one trial has a blank standard deviation.

Deadline miss rate includes attending requests that finish late or fail to complete. Weighted tardiness sums minutes late times squared urgency for completed jobs only. Inspect tardiness together with deadline misses and completion, since finishing fewer jobs can reduce the tardiness sum. Cascade wait is measured among jobs that start. Overall completion uses all submissions, while attendance-adjusted completion uses attending requests. Execution time measures timetable generation, including GA search. Shared scenario generation, held-out evaluation, and plotting happen outside the timer.
