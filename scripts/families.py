"""A look back after the final score: which test families hold the noise, and does the
result survive without the noisiest one? Also picks the sample for the demo page."""
import collections, json, random, sys

from study import ROOT, judge, load, np, score

rows, _ = load("test")
m = judge.model()
for r in rows:
    r["chance"] = judge.chance(r["step"].clues, m)
slow = [r for r in rows if r["slower"]]
fam = lambda r: r["single_alert_series_signature_suite"]
weight = collections.Counter()
for r in slow:
    if not r["real"]:
        weight[fam(r)] += r["w"]
total = sum(weight.values())
top = weight.most_common(3)


def scores(keep):
    y, w = np.array([r["real"] for r in keep]), np.array([r["w"] for r in keep])
    out = {"alerts": len(keep), "noise": int((~y).sum()), "slowproof": round(100 * score(np.array([r["chance"] for r in keep]), y, w), 1)}
    return {**out, **{k: round(100 * score(np.array([r["rules"][k] for r in keep], float), y, w), 1) for k in keep[0]["rules"]}}


res = {"noise by family, pushes equal": {k: round(100 * v / total, 1) for k, v in top}, "slower, without " + top[0][0]: scores([r for r in slow if fam(r) != top[0][0]]),
       "slower, first alerts of a family (no record)": None}
new = [r for r in slow if abs(r["step"].clues["record"]) < 1e-9]
res["slower, first alerts of a family (no record)"] = {"alerts": len(new)}
for r in rows:
    r["bare"] = judge.chance({**r["step"].clues, "record": 0.0}, m)
for name, part in (("slower", slow), ("faster", [r for r in rows if not r["slower"]])):
    y, w = np.array([r["real"] for r in part]), np.array([r["w"] for r in part])
    res[name + ", slowproof given no record"] = round(100 * score(np.array([r["bare"] for r in part]), y, w), 1)
quiet = [r for r in slow if r["chance"] < judge.NOISE and fam(r) != top[0][0]]
res["likely noise, without " + top[0][0]] = {"alerts": len(quiet), "really real, pushes equal": round(100 * sum(r["w"] for r in quiet if r["real"]) / sum(r["w"] for r in quiet), 1)}
for path in ("study/families.json", "src/slowproof/lookback.json"):
    (ROOT / path).write_text(json.dumps(res, indent=1) + "\n")
print(json.dumps(res, indent=1))

# Demo sample: 12 pushes drawn with a fixed seed from the later part, 6 of each verdict, one slower alert each.
rnd, pick = random.Random(2026), []
for real in (True, False):
    by = collections.defaultdict(list)
    for r in slow:
        if r["real"] == real:
            by[r["push"]].append(r)
    for p in rnd.sample(sorted(by), 6):
        pick.append(rnd.choice(sorted(by[p], key=lambda r: r["single_alert_id"])))
raw = {}
for line in open(ROOT / "data/windows.jsonl"):
    d = json.loads(line)
    raw[d["single_alert_id"]] = d
out = []
for r in pick:
    d = raw[r["single_alert_id"]]
    c = r["step"].clues
    out.append({"family": fam(r), "way": 1 if d["single_alert_series_signature_lower_is_better"] == "True" else -1, "real": r["real"], "t": r["rules"]["Mozilla's own t value"],
                "family_count": r["rules"]["tests of the family that moved"], "others_count": r["rules"]["number of alerts in the push"], "record": c["record"],
                "at": min(len(d["before"]), 40), "runs": [[round(v, 2) for v in run[:12]] for run in d["before"][-40:] + d["after"]]})
(ROOT / "src/slowproof/sample.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
print([(o["family"], o["real"], o["t"], round(r["chance"], 2)) for o, r in zip(out, pick)])
