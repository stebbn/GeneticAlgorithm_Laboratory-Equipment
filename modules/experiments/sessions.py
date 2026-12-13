"""Persistent simulated check-ins and matched online-policy research tables."""

from collections import Counter
from dataclasses import asdict
from itertools import groupby

from modules.config import GAConfig
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, return_type
from modules.scheduling.rolling import Arrival, QueueRequest


def hhmm(minute):
    return "" if minute is None else f"{minute // 60:02}:{minute % 60:02}"


def snapshot(day, session_id, random_count):
    requests = []
    # A manual check-in can follow a dispatch in the same simulated minute.
    # Keep that boundary so replay cannot move the newcomer ahead of a commitment.
    phase = 0
    last_time = None
    for event in day.events:
        if event["time"] != last_time:
            phase = 0
            last_time = event["time"]
        if event["event"] == "started":
            phase += 1
        if event["event"] == "arrived":
            i = event["request"]
            requests.append(
                {
                    "request": asdict(day.requests[i]),
                    "actual": day.actual[i],
                    "outcome": return_type(day.requests[i].duration, day.actual[i]),
                    "source": "random" if i <= random_count else "manual",
                    "phase": day.phases[i] if day.queue else phase,
                }
            )
    return {
        "version": 2 if day.queue else 1,
        "session_id": session_id,
        "policy": day.policy,
        "status": "complete" if day.now == day.closing else "partial",
        "now": day.now,
        "opening": day.closing - day.lab.minutes,
        "closing": day.closing,
        "machines": dict(Counter(m.equipment for m in day.lab.machines)),
        "seed": day.seed,
        "ga": asdict(day.config),
        "arrivals": requests,
        "events": day.events.copy(),
    }


REQUEST_FIELDS = (
    "session_id",
    "session_status",
    "request_id",
    "data_type",
    "source",
    "equipment",
    "requested_at",
    "requested_minute",
    "duration_minutes",
    "deadline",
    "urgency",
)
SERVICE_FIELDS = (
    *REQUEST_FIELDS,
    "policy",
    "machine",
    "provisional_start",
    "actual_start",
    "actual_finish",
    "wait_minutes",
    "status",
    "on_time",
)


QUEUE_REQUEST_FIELDS = REQUEST_FIELDS[:-2]
QUEUE_SERVICE_FIELDS = (
    *QUEUE_REQUEST_FIELDS,
    "policy",
    "machine",
    "provisional_start",
    "actual_start",
    "actual_finish",
    "wait_minutes",
    "status",
    "excess_wait",
    "excessive",
    "duration_group",
    "service_minutes",
    "actual_duration",
    "duration_difference",
    "return_type",
)


def tables(record, policy, events, slots=()):
    planned = {s.request.id: hhmm(s.start) for s in slots}
    starts = {e["request"]: e for e in events if e["event"] == "started"}
    ends = {
        e["request"]: e
        for e in events
        if e["event"] in ("completed", "unfinished", "never_started")
    }
    requests, outcomes = [], []
    for item in record["arrivals"]:
        queue = record.get("version", 1) == 2
        r = (QueueRequest if queue else Arrival)(**item["request"])
        row = {
            "session_id": record["session_id"],
            "session_status": record["status"],
            "request_id": r.id,
            "data_type": "simulated",
            "source": item["source"],
            "equipment": r.equipment,
            "requested_at": hhmm(r.arrival),
            "requested_minute": r.arrival,
            "duration_minutes": r.duration,
        }
        if not queue:
            row.update(deadline=hhmm(r.deadline), urgency=r.urgency)
        requests.append(row)
        start, end = starts.get(r.id), ends.get(r.id)
        status = end["event"] if end else ("running" if start else "waiting")
        finish = end["time"] if status == "completed" else None
        outcomes.append(
            dict(
                row,
                policy=policy,
                machine=start["machine"] if start else "",
                provisional_start=planned.get(r.id, ""),
                actual_start=hhmm(start["time"] if start else None),
                actual_finish=hhmm(finish),
                wait_minutes=start["time"] - r.arrival if start else None,
                status=status,
            )
        )
        if queue and not start:
            outcomes[-1]["wait_minutes"] = record["now"] - r.arrival
        if queue:
            config = GAConfig(**record["ga"])
            threshold = config.prolonged_threshold(
                record["closing"] - record["opening"]
            )
            wait = outcomes[-1]["wait_minutes"]
            outcomes[-1].update(
                actual_duration=item["actual"] if finish is not None else None,
                duration_difference=item["actual"] - r.duration
                if finish is not None
                else None,
                return_type=return_type(r.duration, item["actual"])
                if finish is not None
                else None,
                excess_wait=max(0, wait - threshold),
                excessive=wait > threshold,
                duration_group=config.band(r.duration),
                service_minutes=(end["time"] if end else record["now"]) - start["time"]
                if start
                else 0,
            )
        if not queue:
            outcomes[-1]["on_time"] = (
                finish <= r.deadline if finish is not None else False if end else None
            )
    return requests, outcomes


def replay(record, policy):
    if record["status"] != "complete":
        raise ValueError("Choose a completed day for a matched comparison")
    lab = Lab.from_counts(record["machines"], record["closing"] - record["opening"])
    queue = record.get("version", 1) == 2
    day = LiveDay(
        lab,
        record["opening"],
        record["seed"],
        policy,
        GAConfig(**{"shared_projection": False, **record["ga"]}),
        queue=queue,
    )
    for (minute, phase), batch in groupby(
        record["arrivals"], key=lambda a: (a["request"]["arrival"], a["phase"])
    ):
        if not queue or day.now < minute:
            day.advance(minute)
        if queue and phase and (day.dispatch_minute != minute or phase > day.phase):
            day.dispatch()
        for item in batch:
            day.add(
                (QueueRequest if queue else Arrival)(**item["request"]), item["actual"]
            )
    day.advance(day.closing)
    return day
