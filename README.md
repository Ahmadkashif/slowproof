# slowproof

A benchmark alert says "slower", and someone spends hours finding out that it was noise. slowproof looks at the history of the timings and gives the chance that the slowdown is real, with its reasons.

![Twelve real alerts, each with the chance that it is real](demo/screenshot.png)

## Quick start

```sh
uv run slowproof demo                      # 12 real Mozilla alerts, writes demo/index.html
uv run slowproof example timings.csv       # made-up timings to try
uv run slowproof check timings.csv
```

```
 78%  likely real: copy file got slower at r46, 60.24 to 67.75 (+12.5%)
      the step is 9 times the usual spread
      2 other tests moved at the same time, 2 of its own family
```

Your CSV needs `benchmark`, `run` and `value`, oldest run first. A run can have several rows. Add a `family` column to group related tests. Use `--higher-is-better` for scores and `--both` to see what got faster.

**Keep a record.** Pass `--record verdicts.csv` with the columns `family` and `verdict` (`real` or `noise`) for alerts you have already checked. It matters more than anything else here, as the results show.

## How it works

It finds places where the level changes, comparing 12 runs on each side. Then it asks five questions:

1. How big is the step beside the usual spread?
2. Does it really start where the alert points? Real ones usually do.
3. How many tests of the same family moved at the same time?
4. How many tests of any kind moved?
5. How often were earlier alerts of this family real?

The answers are added up with five weights, fitted on 5,714 older alerts (`src/slowproof/model.json`). No language model is used.

## Results

Mozilla published its performance alerts with the verdict its engineers gave. The oldest 60% of the code changes were used for design. The later 40% were scored once.

The score is how often a real alert ranks above a false one. 50% is a coin toss. One code change can raise 200 alerts, so every code change counts the same.

| Later alerts | "Slower" (1,677) | "Faster" (2,228) |
|---|---|---|
| **slowproof** | **81.7%** (76.4 to 86.0) | **78.3%** (73.5 to 83.1) |
| The family's record alone | 80.8% | 67.7% |
| Tests of the family that moved | 66.0% | 70.0% |
| Number of tests that moved | 65.5% | 71.0% |
| Mozilla's own score (t value) | 51.0% | 62.7% |
| Size of the change | 38.6% | 37.8% |

**For slowdowns, slowproof does not clearly beat the family's record alone.** The lead is 0.9 points, with a 95% interval from -3.2 to 4.8. For speedups the lead over the best simple rule is 7.3 points (2.3 to 12.7).

What the verdicts meant for "slower" alerts:

| Verdict | Alerts | Really real |
|---|---|---|
| likely real | 1,331 | 88.9% |
| unclear | 293 | 70.5% |
| likely noise | 53 | 7.6% |

About 70% of all alerts were real, so "unclear" tells you nothing new. It covers almost half of the code changes.

Looking back after the final score (`study/families.json`):
- **With no record, slowproof scores only 58.1% on slowdowns** (65.7% on speedups). In your own project, expect little until you have a record.
- One noisy family made up 22% of the false alarms. Without it slowproof scores 76.5% and the record alone 75.4%.
- On the older alerts, in five rounds of fitting and checking, "likely noise" was wrong 39% of the time. The 7.6% above is the lucky end. Don't close an alert on this verdict alone.

## Limits

- It gives a chance, not proof. When it matters, run the benchmark again.
- It was measured on Mozilla's alerts only. Finding steps in your own CSV uses the same clues, but was tested on made-up timings only.
- A family's record was taken from alerts at least 7 days older. The data doesn't say when each verdict was given, so some may have come later than that.
- Some of Mozilla's verdicts look wrong in the plots, so no method could reach 100%.
- Before the split, three simple rules were seen scored over all the alerts. None of them was tuned on that.
- It needs 6 runs on each side of a step, and sees best with 12.

## Repeat the study

`DATA_LICENSES.md` has the two downloads. Then:

```sh
python -I scripts/extract.py data
uv run --group study python scripts/study.py design    # also: fit, test
uv run --group study python scripts/families.py
```

## Data

Mozilla performance time series dataset, CC BY 4.0. Twelve histories from it are in this repo, chosen at random. See `DATA_LICENSES.md`. The code is MIT.
