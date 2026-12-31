"""Keep only what slowproof needs from Mozilla's files.

Columns with staff names, emails and free notes are never read into the output.
Usage: python -I extract.py data
"""
import bisect, collections, csv, io, json, pathlib, sys, zipfile

csv.field_size_limit(10**8)
data = pathlib.Path(sys.argv[1])
KEEP = ["single_alert_id", "alert_summary_id", "alert_summary_status", "single_alert_status", "signature_id", "alert_summary_repository", "push_timestamp",
        "alert_summary_push_id", "single_alert_is_regression", "single_alert_manually_created", "single_alert_amount_pct", "single_alert_t_value",
        "single_alert_prev_value", "single_alert_new_value", "single_alert_noise_profile", "single_alert_series_signature_lower_is_better",
        "single_alert_series_signature_suite", "alert_summary_framework"]
with open(data / "moz_alerts.csv", newline="") as f:
    alerts = [{k: r[k] for k in KEEP} for r in csv.DictReader(f)]
wanted = collections.defaultdict(list)
for a in alerts:
    wanted[a["alert_summary_repository"], a["signature_id"].split(".")[0]].append(a)
BEFORE, AFTER = 100, 24
found = missing = 0
out = open(data / "windows.jsonl", "w")
outer = zipfile.ZipFile(data / "timeseries-data.zip")
for part in outer.namelist():
    if not part.endswith(".zip") or "MACOSX" in part:
        continue
    with outer.open(part) as raw, zipfile.ZipFile(raw) as inner:
        for name in inner.namelist():
            if not name.endswith(".csv") or "MACOSX" in name:
                continue
            with inner.open(name) as g:
                rows = csv.reader(io.TextIOWrapper(g, "utf-8", newline=""))
                head = next(rows)
                r, s, t, v, p = (head.index(c) for c in ("repository_name", "signature_id", "push_timestamp", "value", "push_id"))
                got = collections.defaultdict(list)
                key = None
                for row in rows:
                    key = (row[r], row[s].split(".")[0])
                    if row[v]:
                        got[(row[t], int(float(row[p])))].append(float(row[v]))
            line = sorted((ts, pid, vals) for (ts, pid), vals in got.items())
            place = {pid: i for i, (_, pid, _) in enumerate(line)}
            for a in wanted.get(key, ()):
                i = place.get(int(float(a["alert_summary_push_id"])))
                if i is None:
                    missing += 1
                    continue
                found += 1
                out.write(json.dumps({**a, "before": [v for _, _, v in line[max(0, i - BEFORE):i]], "after": [v for _, _, v in line[i:i + AFTER]]}) + "\n")
    print(part, found, "alerts placed,", missing, "not", flush=True)
