# Genetic Algorithm-Based Scheduling of University Laboratory Equipment Reservations

CSC 171 research prototype for a laboratory that publishes one static daily timetable. It compares standard first-come, first-served (FCFS), buffered FCFS, and a permutation genetic algorithm (GA) trained on simulated disruptions. All request data and probabilities are synthetic.

Install the Python dependencies with `python -m pip install -r requirements.txt`.

A lab has a closing time and a set of named machines for each equipment type.

Generate synthetic requests with a fixed seed to reproduce the same workload.

FCFS processes submission order and breaks ties by request ID.

Run the scheduling checks with `python -m unittest discover -s tests`.
