"""Illustrative minute costs. Each machine has its own state."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Preparation:
    model: str = "fixed"
    minutes: int = 0
    change: int = 0
    reset: int = 0

    def __post_init__(self):
        if self.model not in ("fixed", "persistent", "reset"):
            raise ValueError("Unknown preparation model")
        if any(
            type(v) is not int or v < 0 for v in (self.minutes, self.change, self.reset)
        ):
            raise ValueError("Preparation times must be nonnegative whole minutes")
        if self.reset and self.model != "reset":
            raise ValueError("Reset minutes require the reset model")

    def time(self, previous, target):
        if self.model == "fixed" or previous == target:
            return self.minutes
        return self.minutes + self.change

    def after(self, target):
        return "default" if self.model == "reset" else target


def preparation_rules(mode="sequence"):
    if mode not in ("none", "fixed", "sequence", "reset"):
        raise ValueError("Invalid preparation mode")
    if mode == "none":
        return {}
    rules = {"Microscope": Preparation(minutes=2), "Centrifuge": Preparation(minutes=2)}
    rules["Spectrophotometer"] = {
        "fixed": Preparation(minutes=3),
        "sequence": Preparation("persistent", 2, 2),
        "reset": Preparation("reset", 2, 2, 1),
    }[mode]
    return rules
