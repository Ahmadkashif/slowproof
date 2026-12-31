"""Decide how likely it is that a step in a benchmark is real.

A benchmark is a list of runs, oldest first. Each run is a list of one or more
timings. An alert says "it changed at this run". Five questions are asked:
  jump      how big is the step beside the usual spread, right where it starts?
  moved     how far from the alert does the step really start?
  family    how many tests of the same family moved at the same run?
  others    how many tests of any kind moved at the same run?
  record    how often were earlier alerts of this family real?
"""
import dataclasses
import json
import math
import pathlib
import statistics

CLUES = ["jump", "moved", "family", "others", "record"]
LEAST = 6                   # runs needed on each side
SIDE = 12                   # runs compared on each side
EARLIER, LATER = 14, 8      # how far from the alert the start is searched for
REAL, NOISE = 0.75, 0.5


def t_value(before, after):
    """The usual size of a step compared with the spread on both sides (Welch's t)."""
    if len(before) < 2 or len(after) < 2:
        return 0.0
    gap = abs(statistics.fmean(after) - statistics.fmean(before))
    v = statistics.variance(before) / len(before) + statistics.variance(after) / len(after)
    if v <= 1e-18 * gap * gap:
        return 99.0 if gap else 0.0
    return min(99.0, gap / math.sqrt(v))


def flat(runs):
    return [v for run in runs for v in run]


def spread(values):
    m = statistics.median(values)
    return statistics.median([abs(v - m) for v in values])


def true_start(runs, at, way):
    """The run near `at` where the step in this direction is sharpest."""
    mid = [statistics.median(r) for r in runs[max(0, at - EARLIER - SIDE):at + LATER + SIDE]]
    shift = max(0, at - EARLIER - SIDE)
    best, where = -math.inf, at
    for i in range(max(LEAST, at - EARLIER), min(len(runs) - LEAST, at + LATER) + 1):
        a, b = mid[max(0, i - SIDE - shift):i - shift], mid[i - shift:i - shift + SIDE]
        t = t_value(a, b) * (1 if way * (statistics.fmean(b) - statistics.fmean(a)) > 0 else -1)
        if t > best + 1e-9 or (abs(t - best) <= 1e-9 and abs(i - at) < abs(where - at)):
            best, where = t, i
    return where


@dataclasses.dataclass
class Step:
    alert: int              # the run that the alert points at
    at: int                 # the run where the step really starts
    before: float
    after: float
    clues: dict
    chance: float = 0.0

    @property
    def change(self):
        """Percent of the value before."""
        return 100 * (self.after - self.before) / abs(self.before) if self.before else 0.0

    @property
    def verdict(self):
        return "likely real" if self.chance >= REAL else "likely noise" if self.chance < NOISE else "unclear"


def measure(runs, at, way, family=1, others=1, real=0, noise=0):
    """Clues about one alert. way: +1 if the numbers went up, -1 if down. family and others
    count this test too. real and noise count earlier verdicts for the family."""
    start = true_start(runs, at, way)
    past, ahead = runs[:start], runs[start:]
    a3, b3 = flat(past[-3:]), flat(ahead[:3])
    gap = way * (statistics.median(b3) - statistics.median(a3))
    usual = spread(flat(past[-SIDE:])) + spread(flat(ahead[:SIDE])) + 1e-6 * abs(statistics.median(a3)) + 1e-12
    clues = {"jump": math.log1p(max(0.0, min(30.0, gap / usual))), "moved": math.log1p(abs(start - at)), "family": math.log(max(1, family)),
             "others": math.log(max(1, others)), "record": math.log((real + 1.4) / (noise + 0.6)) - math.log(1.4 / 0.6)}
    return Step(at, start, statistics.median(flat(past[-SIDE:])), statistics.median(flat(ahead[:SIDE])), clues)


def model():
    return json.loads(pathlib.Path(__file__).with_name("model.json").read_text())


def chance(clues, m):
    s = m["start"] + sum(m["weights"][c] * clues[c] for c in CLUES)
    return 1 / (1 + math.exp(-s))


def judge(runs, at, way, m=None, **more):
    step = measure(runs, at, way, **more)
    step.chance = chance(step.clues, m or model())
    return step


def find(runs, least=7.0):
    """[(run, way)] where the level jumps: a t value of at least `least`, at its peak."""
    mid = [statistics.median(r) for r in runs]
    t = [0.0] * len(mid)
    for i in range(LEAST, len(mid) - LEAST + 1):
        t[i] = t_value(mid[max(0, i - SIDE):i], mid[i:i + SIDE])
    out = []
    for i in sorted(range(len(t)), key=lambda i: (-t[i], i)):
        if t[i] < least:
            break
        if all(abs(i - j) >= SIDE for j, _ in out):
            out.append((i, 1 if statistics.fmean(mid[i:i + SIDE]) > statistics.fmean(mid[max(0, i - SIDE):i]) else -1))
    return sorted(out)
