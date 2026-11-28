from collections import defaultdict
from statistics import mean

from core.errors import DomainError

from .sweep_input import Direction, LoadMode


def check_applied_load(reading, rated_load):
    tolerance = max(1, rated_load * 0.05)
    target = 0 if reading.load_mode == LoadMode.BENCH else rated_load
    if abs(reading.applied_load_mnm - target) > tolerance:
        raise DomainError(409, "reading load outside fixture tolerance")


def backlash_features(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["load_mode"], row["direction"]].append(row["stop_angle_mdeg"])

    features = {}
    for load in LoadMode:
        forward = groups[load, Direction.FORWARD]
        reverse = groups[load, Direction.REVERSE]
        if len(forward) != 2 or len(reverse) != 2:
            raise DomainError(409, f"{load.value} requires two forward and two reverse readings")
        clearance = mean(forward) - mean(reverse)
        if min(forward) <= max(reverse):
            raise DomainError(409, f"{load.value} stop ranges overlap; check encoder orientation")
        features[f"{load.value}_backlash"] = clearance
    features["repeat_spread"] = max(max(angles) - min(angles) for angles in groups.values())
    return features
