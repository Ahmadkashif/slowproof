"""Read timings from a CSV file, find the steps, and judge each one."""
import collections
import csv
import math

from . import judge


class BadTable(ValueError):
    pass


def read(path):
    """Returns (runs in order, {benchmark: {run: [timings]}}, {benchmark: family}).

    Columns: benchmark, run, value, and optionally family. Runs are ordered by where
    they first appear, so the file must go from old to new.
    """
    order, data, family = {}, collections.defaultdict(lambda: collections.defaultdict(list)), {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        missing = {"benchmark", "run", "value"} - set(rows.fieldnames or [])
        if missing:
            raise BadTable(f"missing column: {', '.join(sorted(missing))}")
        for n, r in enumerate(rows, 2):
            try:
                v = float(r["value"])
            except (TypeError, ValueError):
                raise BadTable(f"line {n}: {r['value']!r} is not a number") from None
            if not math.isfinite(v):
                raise BadTable(f"line {n}: {r['value']!r} is not a number")
            order.setdefault(r["run"], len(order))
            data[r["benchmark"]][r["run"]].append(v)
            family[r["benchmark"]] = r.get("family") or r["benchmark"]
    if not data:
        raise BadTable("no timings in the file")
    return list(order), data, family


def read_record(path):
    """Earlier verdicts. Columns: family, verdict (real or noise)."""
    out = collections.defaultdict(lambda: [0, 0])
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        if {"family", "verdict"} - set(rows.fieldnames or []):
            raise BadTable("the record needs the columns family and verdict")
        for n, r in enumerate(rows, 2):
            word = (r["verdict"] or "").strip().lower()
            if word not in ("real", "noise"):
                raise BadTable(f"line {n}: the verdict must be real or noise, not {word!r}")
            out[r["family"]][word == "noise"] += 1
    return out


def check(order, data, family, record=None, higher_is_better=False, both=False):
    """Every step found, surest first: [(benchmark, name of the run, slower?, Step)]."""
    place = {r: i for i, r in enumerate(order)}
    found = []
    for name in sorted(data):
        names = sorted(data[name], key=place.__getitem__)
        runs = [data[name][r] for r in names]
        for at, way in judge.find(runs):
            start = judge.true_start(runs, at, way)
            found.append((name, names, runs, at, way, place[names[start]]))
    out = []
    for name, names, runs, at, way, where in found:
        slower = (way > 0) != higher_is_better
        if not slower and not both:
            continue
        near = {n for n, _, _, _, _, w in found if abs(w - where) <= 1}
        real, noise = (record or {}).get(family[name], (0, 0))
        step = judge.judge(runs, at, way, family=sum(family[n] == family[name] for n in near), others=len(near), real=real, noise=noise)
        out.append((name, names[step.at], slower, step))
    return sorted(out, key=lambda x: (-x[3].chance, x[0], x[3].at))


def reasons(step):
    """Plain words for the clues that a reader can check."""
    c, out = step.clues, []
    jump = math.expm1(c["jump"])
    out.append("the step is lost in the usual spread" if jump < 1 else "the step is about as big as the usual spread" if jump < 1.5
               else f"the step is {'over ' if jump > 29.9 else ''}{jump:.0f} times the usual spread")
    if step.at != step.alert:
        off = abs(step.at - step.alert)
        out.append(f"it really starts {off} run{'' if off == 1 else 's'} {'before' if step.at < step.alert else 'after'} the alert")
    fam, oth = round(math.exp(c["family"])), round(math.exp(c["others"]))
    out.append(f"{oth - 1} other test{'' if oth == 2 else 's'} moved at the same time, {fam - 1 or 'none'} of its own family" if oth > 1 else "no other test moved")
    if abs(c["record"]) > 1e-9:
        out.append("earlier alerts of this family were " + ("mostly real" if c["record"] > 0.3 else "often noise" if c["record"] < -0.3 else "mixed"))
    return out
