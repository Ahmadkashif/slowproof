"""Fit on the earlier alerts, score on the later ones. Usage: study.py design | fit | test

One push can raise 200 alerts, so every push counts the same: each alert weighs
1 / (alerts of that push). The score is the chance that a real alert is ranked
above a noise alert. 50% is a coin toss.
"""
import collections, datetime, json, pathlib, random, sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from slowproof import judge

SPLIT = 0.6         # share of the pushes, oldest first, used for design


def load(part):
    rows = [json.loads(x) for x in open(ROOT / "data/windows.jsonl")]
    push = lambda r: (r["alert_summary_repository"], r["alert_summary_push_id"])
    suite = lambda r: r["single_alert_series_signature_suite"]
    others = collections.Counter(push(r) for r in rows)
    family = collections.Counter((push(r), suite(r)) for r in rows)
    keep = [r for r in rows if r["single_alert_status"] in ("3.0", "4.0") and r["single_alert_manually_created"] != "True"
            and len(r["before"]) >= 12 and len(r["after"]) >= 6]
    known = collections.defaultdict(lambda: collections.defaultdict(list))      # suite -> push -> verdicts
    for r in keep:
        known[suite(r)][r["push_timestamp"], push(r)].append(r["single_alert_status"] == "4.0")
    times = sorted({r["push_timestamp"] for r in keep})
    cut = times[int(SPLIT * len(times))]
    keep = [r for r in keep if (r["push_timestamp"] < cut) == (part == "design")]
    side = collections.Counter((push(r), r["single_alert_is_regression"]) for r in keep)
    for r in keep:
        slower = r["single_alert_is_regression"] == "True"
        way = 1 if slower == (r["single_alert_series_signature_lower_is_better"] == "True") else -1
        # Only verdicts on pushes at least a week older are used. Each older push counts once.
        week = str(datetime.datetime.fromisoformat(r["push_timestamp"]) - datetime.timedelta(days=7))
        old = [sum(v) / len(v) for (t, _), v in known[suite(r)].items() if t < week]
        runs = r["before"] + r["after"]
        step = judge.measure(runs, len(r["before"]), way, family[push(r), suite(r)], others[push(r)], sum(old), len(old) - sum(old))
        r.update(real=r["single_alert_status"] == "4.0", slower=slower, push=push(r), step=step, x=[step.clues[c] for c in judge.CLUES],
                 w=1 / side[push(r), r["single_alert_is_regression"]])
        near = [np.median(v) for v in r["before"][-24:]], [np.median(v) for v in r["after"][:12]]
        r["rules"] = {"Mozilla's own t value": float(r["single_alert_t_value"] or 0), "size of the change in percent": float(r["single_alert_amount_pct"] or 0),
                      "t value, 24 runs before and 12 after": judge.t_value(*near), "number of alerts in the push": others[push(r)],
                      "earlier verdicts for the family": step.clues["record"], "tests of the family that moved": family[push(r), suite(r)]}
        del r["before"], r["after"]
    return keep, cut


def score(s, y, w):
    o = np.argsort(s, kind="stable")
    s, y, w = np.asarray(s, float)[o], y[o], w[o]
    _, start = np.unique(s, return_index=True)
    p, n = np.add.reduceat(w * y, start), np.add.reduceat(w * ~y, start)
    return float((p * (np.cumsum(n) - n / 2)).sum() / (p.sum() * n.sum()))


def fit(X, y, w, pull=0.03):
    m, s = X.mean(0), X.std(0)
    Z, w, b = np.c_[(X - m) / s, np.ones(len(X))], w / w.sum(), np.zeros(X.shape[1] + 1)
    R = pull * np.eye(len(b)); R[-1, -1] = 0
    for _ in range(40):
        p = 1 / (1 + np.exp(-Z @ b))
        b -= np.linalg.solve((Z * (w * p * (1 - p))[:, None]).T @ Z + R, Z.T @ (w * (p - y)) + R @ b)
    return b[:-1] / s, float(b[-1] - (b[:-1] / s * m).sum())


def arrays(rows):
    return np.array([r["x"] for r in rows]), np.array([r["real"] for r in rows]), np.array([r["w"] for r in rows]), np.array([r["slower"] for r in rows])


def interval(rows, a, b=None, seed=1):
    """95% interval from drawing whole pushes again, for a score or for a lead."""
    y, w = np.array([r["real"] for r in rows]), np.array([r["w"] for r in rows])
    at = collections.defaultdict(list)
    for i, r in enumerate(rows):
        at[r["push"]].append(i)
    keys, rnd, out = list(at), random.Random(seed), []
    for _ in range(1500):
        i = np.array([j for k in rnd.choices(keys, k=len(keys)) for j in at[k]])
        out.append(score(a[i], y[i], w[i]) - (score(b[i], y[i], w[i]) if b is not None else 0))
    return [round(100 * float(v), 1) for v in np.percentile(out, [2.5, 97.5])]


def report(rows, chance):
    out = {}
    y, w = np.array([r["real"] for r in rows]), np.array([r["w"] for r in rows])
    out["alerts"], out["pushes"], out["noise alerts"] = len(rows), len({r["push"] for r in rows}), int((~y).sum())
    out["noise share, pushes equal"] = round(100 * float((w * ~y).sum() / w.sum()), 1)
    out["score"] = {"slowproof": [round(100 * score(chance, y, w), 1), *interval(rows, chance)]}
    out["lead"] = {}
    for k in rows[0]["rules"]:
        s = np.array([r["rules"][k] for r in rows], float)
        out["score"][k] = [round(100 * score(s, y, w), 1), *interval(rows, s)]
        out["lead"][k] = [round(100 * (score(chance, y, w) - score(s, y, w)), 1), *interval(rows, chance, s)]
    out["score, every alert equal"] = {"slowproof": round(100 * score(chance, y, np.ones(len(y))), 1), **{k: round(100 * score(np.array([r["rules"][k] for r in rows], float), y, np.ones(len(y))), 1) for k in rows[0]["rules"]}}
    bands = {"likely real": chance >= judge.REAL, "unclear": (chance < judge.REAL) & (chance >= judge.NOISE), "likely noise": chance < judge.NOISE}
    out["verdicts"] = {k: {"alerts": int(b.sum()), "share of alerts, pushes equal": round(100 * float(w[b].sum() / w.sum()), 1), "really real": round(100 * float((w * y)[b].sum() / w[b].sum()), 1) if b.any() else None} for k, b in bands.items()}
    return out


if __name__ == "__main__":
    what = sys.argv[1]
    rows, cut = load("test" if what == "test" else "design")
    X, y, w, slower = arrays(rows)
    path = ROOT / "src/slowproof/model.json"
    if what == "design":
        days = np.array(sorted({r["push_timestamp"] for r in rows}))
        fold = np.searchsorted(days, [r["push_timestamp"] for r in rows]) * 5 // len(days)
        chance, bare = np.zeros(len(rows)), np.zeros(len(rows))
        few = [i for i, c in enumerate(judge.CLUES) if c != 'record']
        for f in range(5):
            b, c = fit(X[fold != f], y[fold != f], w[fold != f])
            chance[fold == f] = 1 / (1 + np.exp(-(X[fold == f] @ b + c)))
            b, c = fit(X[fold != f][:, few], y[fold != f], w[fold != f])
            bare[fold == f] = X[fold == f][:, few] @ b + c
        print('without the record', [round(100 * score(bare[k], y[k], w[k]), 1) for k in (slower, ~slower)])
    elif what == "fit":
        b, c = fit(X, y, w)
        path.write_text(json.dumps({"alerts": len(rows), "before": cut, "weights": {k: round(float(v), 3) for k, v in zip(judge.CLUES, b)}, "start": round(c, 3)}, indent=1) + "\n")
        sys.exit(print(path.read_text()))
    else:
        m = json.loads(path.read_text())
        chance = np.array([judge.chance(r["step"].clues, m) for r in rows])
    res = {"cut": cut}
    for name, keep in (("slower", slower), ("faster", ~slower)):
        res[name] = report([r for r, k in zip(rows, keep) if k], chance[keep])
    text = json.dumps(res, indent=1) + "\n"
    (ROOT / f"study/{what}.json").write_text(text)
    if what == "test":
        (ROOT / "src/slowproof/results.json").write_text(text)
    print(text)
