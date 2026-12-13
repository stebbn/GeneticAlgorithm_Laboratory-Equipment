# Version 2 project status

The preparation-aware study completed 180 matched days across six workloads and 1,080 policy-day replays. The desktop includes selectable preparation and uncertainty profiles, machine timelines, request logs and matched comparison exports.

- [Version 2 results and limitations](STUDY_RESULTS.md)
- [Version 2 setup and commands](../README.md)
- [Version 1 status report](v1/PROJECT_STATUS_REPORT.md)
- [Version 1 study](v1/STUDY_RESULTS.md)

## Simplification report | 13 December 2026

The starting point was the working tree with both scheduling engines present. The counts include package markers and exclude virtual environments, installed tools and generated outputs. Physical lines include comments and whitespace. The last column excludes blank lines and lines starting with a comment after indentation.

| Scope | Python files | Physical lines | Nonblank, noncomment lines |
| --- | ---: | ---: | ---: |
| Application before | 45 | 4,387 | 3,990 |
| Application after | 29 | 3,573 | 3,248 |
| Application and tests before | 53 | 5,138 | 4,647 |
| Application and tests after | 36 | 4,224 | 3,823 |

Direct runtime dependencies stayed at **3**. NumPy supplies seeded sampling and calculations, Matplotlib renders research figures, and Pillow resizes images in Results. Tkinter comes with the Python distribution used for testing.

## What changed

| Previous structure | Current structure and reason |
| --- | --- |
| Two dispatch paths, deadline policies and older genetic search | LiveDay handles interactive use and replay. Removing the old scheduler, EDF and GA-Wait leaves one set of rules for equipment availability and closing. |
| Separate short policy wrappers and genetic operator files | [Heuristics](../modules/algorithms/heuristics.py) lists four priority orders together. [Search](../modules/algorithms/search.py) places the operators above the generation loop. Random and GA-Fair share starting orders and a distinct-order budget. |
| Separate profile and statistics modules | Workloads owns return profiles. Comparison calculates paired intervals alongside the daily records they describe. |
| Separate startup module, duplicated results callbacks and form defaults | The entry point launches Tkinter. Opening an existing run and finishing a new one use the same Results method. Named settings and shared defaults replace positional inputs. The four tabs, policy checkboxes and progress display remain. |
| Older export branches and variable-probability legacy preset | New exports use the current schema. Session replay needs preparation rules. Historical findings remain in [v1](v1/) and [v2](v2/). |

## Reading and checking the system

Start with [LiveDay](../modules/scheduling/live_day.py). Follow preview into [projection](../modules/scheduling/projection.py), then read the priority orders and search loop. Return to dispatch to see which assignments actually begin. A projected start may change when a machine becomes free early.

Three pieces still require care.

- The event loop tracks preparation, service and reset separately. A machine can be occupied while its next student is still waiting. Arrival phases preserve the order of manual check-ins made within one simulated minute.
- The projection evaluates alternatives against shared duration samples. It must keep future arrivals and realized durations hidden. Small-queue exhaustive checks measure how often the limited search finds the best projected order.
- Experiments keep matched days together for statistical comparisons. Worker processes handle independent days while the Tkinter thread updates progress. The chart code keeps daily averages, request distributions and duration groups separate because each answers a different question.

## Verification

All 29 tests passed. The fairness test with one busy and one available machine now checks that both searches evaluate all six permutations of three waiting requests.

The primary study used seed 2000000, six workloads and 30 days per workload. Regeneration matched the request fields and realized durations for all 180 saved days. Replaying each saved day under all six policies matched all 1,080 event logs exactly. These checks cover scheduling behavior. Runtime, generated identifiers and rendered image bytes were outside the comparison.

A hidden Tkinter smoke test added two requests, stepped the queue, refreshed the log, ran a one-day comparison with six policies and loaded Results. Visual appearance was not manually reviewed.
