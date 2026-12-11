# Genetic Algorithm-Based Scheduling of University Laboratory Equipment Reservations

CSC 171 research prototype for a laboratory that publishes one static daily timetable. It compares standard first-come, first-served (FCFS), buffered FCFS, and a permutation genetic algorithm (GA) trained on simulated disruptions. All request data and probabilities are synthetic.

Install the Python dependencies with `python -m pip install -r requirements.txt`.

A lab has a closing time and a set of named machines for each equipment type.

Generate synthetic requests with a fixed seed to reproduce the same workload.

FCFS processes submission order and breaks ties by request ID.

Run the scheduling checks with `python -m unittest discover -s tests`.

Timetable CSVs list planned reservations and unscheduled requests separately.

Gantt charts display planned machine time. The fitness plot tracks the best and mean training score.

Each comparison uses the same requests and held-out scenarios for all three methods.

The quick-run tables and charts are in `results/quick/`.

The full experiment outputs are in `results/comprehensive/`.

Run controls distinguish algorithm experiments from correctness checks.

The desktop window runs experiments in the background and displays progress.

Launch the desktop with `python main.py`. Pass `--mode quick` for the terminal benchmark.

The workspace tests check CSV validation and named result exports.
