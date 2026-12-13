"""Persistent simulated check-ins and matched online-policy research tables."""

from collections import Counter
from dataclasses import asdict
from itertools import groupby

from modules.config import GAConfig
from modules.scheduling.live_day import LiveDay
from modules.scheduling.models import Lab, QueueRequest, return_type
from modules.scheduling.preparation import Preparation


def hhmm(minute):
    return "" if minute is None else f"{minute // 60:02}:{minute % 60:02}"


def snapshot(day, session_id, random_count):
    # Preserve same-minute commitments when a manual check-in follows dispatch.
    requests = [
        {
            "request": asdict(request),
            "actual": day.actual[uid],
            "outcome": return_type(request.duration, day.actual[uid]),
            "source": "random" if uid <= random_count else "manual",
            "phase": day.phases[uid],
        }
        for uid, request in day.requests.items()
    ]
    return {
        "preparation": {k: asdict(v) for k, v in day.preparation.items()},
        "version": 2,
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
    "excess_wait",
    "excessive",
    "duration_group",
    "configuration",
    "preparation_minutes",
    "reset_minutes",
    "service_minutes",
    "actual_duration",
    "duration_difference",
    "return_type",
)


def session_config(record):
    if record.get("preparation") is None:
        raise ValueError(
            "Open archived Version 1 results in Results. Replay requires a Version 2 session."
        )
    # Read only active settings from earlier Version 2 exports.
    return GAConfig(
        **{k: v for k, v in record["ga"].items() if k in GAConfig.__dataclass_fields__}
    )


def tables(record, policy, events, slots=()):
    setups = {e["request"]: e for e in events if e["event"] == "preparing"}
    resets = {e["request"]: e for e in events if e["event"] == "reset"}
    planned = {s.request.id: hhmm(s.start + s.preparation) for s in slots}
    starts = {e["request"]: e for e in events if e["event"] == "started"}
    ends = {
        e["request"]: e
        for e in events
        if e["event"] in ("completed", "unfinished", "never_started")
    }
    config = session_config(record)
    threshold = config.prolonged_threshold(record["closing"] - record["opening"])
    requests, outcomes = [], []
    for item in record["arrivals"]:
        r = QueueRequest(**item["request"])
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
        requests.append(row)
        start, end = starts.get(r.id), ends.get(r.id)
        status = end["event"] if end else ("running" if start else "waiting")
        if not start and r.id in setups:
            status = "preparing"
        finish = end["time"] if status == "completed" else None
        outcomes.append(
            dict(
                row,
                policy=policy,
                machine=start["machine"] if start else "",
                provisional_start=planned.get(r.id, ""),
                actual_start=hhmm(start["time"] if start else None),
                actual_finish=hhmm(finish),
                wait_minutes=(start["time"] if start else record["now"]) - r.arrival,
                status=status,
            )
        )
        wait = outcomes[-1]["wait_minutes"]
        outcomes[-1].update(
            configuration=r.configuration,
            preparation_minutes=(
                (start["time"] if start else record["now"]) - setups[r.id]["time"]
            )
            if r.id in setups
            else 0,
            reset_minutes=min(
                record["now"] - finish, record["preparation"][r.equipment]["reset"]
            )
            if r.id in resets
            else 0,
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
    return requests, outcomes


def replay(record, policy, *, diagnostics=None):
    if record["status"] != "complete":
        raise ValueError("Choose a completed day for a matched comparison")
    lab = Lab.from_counts(record["machines"], record["closing"] - record["opening"])
    day = LiveDay(
        lab,
        record["opening"],
        record["seed"],
        policy,
        session_config(record),
        diagnostics=diagnostics,
        preparation={k: Preparation(**v) for k, v in record["preparation"].items()},
    )
    for (minute, phase), batch in groupby(
        record["arrivals"], key=lambda a: (a["request"]["arrival"], a["phase"])
    ):
        if day.now < minute:
            day.advance(minute)
        if phase and (day.dispatch_minute != minute or phase > day.phase):
            day.dispatch()
        for item in batch:
            day.add(QueueRequest(**item["request"]), item["actual"])
    day.advance(day.closing)
    return day
