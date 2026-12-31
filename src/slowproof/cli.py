"""Command line."""
import argparse
import csv
import json
import pathlib
import random
import sys

from . import judge, page, table


def sample():
    """Twelve real Mozilla alerts with the engineers' verdict, and our chance for each."""
    m, out = judge.model(), []
    for s in json.loads(pathlib.Path(__file__).with_name("sample.json").read_text()):
        step = judge.measure(s["runs"], s["at"], s["way"], s["family_count"], s["others_count"])
        step.clues["record"] = s["record"]
        step.chance = judge.chance(step.clues, m)
        out.append((s, step))
    return sorted(out, key=lambda x: -x[1].chance)


def write_example(path):
    """Made-up timings: three tests with one real slowdown, one that jumps about, one steady."""
    rnd = random.Random(7)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["benchmark", "family", "run", "value"])
        for run in range(70):
            for name, family, base, spread in (("open file", "files", 80, 1.5), ("save file", "files", 120, 2), ("copy file", "files", 60, 1), ("search", "search", 200, 6), ("start", "start", 900, 12)):
                slow = 1.12 if family == "files" and run >= 45 else 1.0
                drift = 14 if name == "search" and (run // 13) % 2 else 0
                for _ in range(2):
                    w.writerow([name, family, f"r{run + 1}", round(base * slow + drift + rnd.gauss(0, spread), 2)])


def main(argv=None):
    ap = argparse.ArgumentParser(prog="slowproof", description="When a benchmark says slower, tell a real slowdown from noise.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="find and judge the slowdowns in a CSV of timings")
    c.add_argument("timings", help="CSV with benchmark, run, value and maybe family, oldest run first")
    c.add_argument("--record", help="CSV with earlier verdicts: family, verdict (real or noise)")
    c.add_argument("--higher-is-better", action="store_true", help="for scores, where a lower number is worse")
    c.add_argument("--both", action="store_true", help="show steps that got faster too")
    c.add_argument("--json", action="store_true")
    e = sub.add_parser("example", help="write a made-up CSV to try")
    e.add_argument("out")
    d = sub.add_parser("demo", help="judge 12 real Mozilla alerts and write demo/index.html")
    d.add_argument("--out", default="demo/index.html")
    a = ap.parse_args(argv)
    if a.cmd == "example":
        write_example(a.out)
        print(f"Made-up timings written to {a.out}")
        return 0
    if a.cmd == "demo":
        got = sample()
        print("12 real alerts from Mozilla, drawn at random, 6 of each verdict:\n")
        for s, step in got:
            print(f"  {100 * step.chance:3.0f}%  {step.verdict:12}  Mozilla said {'real ' if s['real'] else 'noise'}  {s['family']}")
        out = pathlib.Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(page.build(got), encoding="utf-8")
        print(f"\nPage written to {out}")
        return 0
    try:
        order, data, family = table.read(a.timings)
        record = table.read_record(a.record) if a.record else None
    except (OSError, UnicodeDecodeError, table.BadTable) as err:
        print(f"slowproof: {err}", file=sys.stderr)
        return 2
    got = table.check(order, data, family, record, a.higher_is_better, a.both)
    if a.json:
        print(json.dumps([{"benchmark": n, "starts_at": run, "slower": slow, "before": s.before, "after": s.after, "change_percent": round(s.change, 2),
                           "chance_real": round(s.chance, 3), "verdict": s.verdict, "why": table.reasons(s)} for n, run, slow, s in got], indent=1))
        return 0
    print(f"{len(data)} benchmarks, {len(order)} runs, {len(got)} step{'' if len(got) == 1 else 's'} found")
    for n, run, slow, s in got:
        print(f"\n{100 * s.chance:3.0f}%  {s.verdict}: {n} got {'slower' if slow else 'faster'} at {run}, {s.before:g} to {s.after:g} ({s.change:+.1f}%)")
        print("      " + "\n      ".join(table.reasons(s)))
    return 0
