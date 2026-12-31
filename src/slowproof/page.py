"""The demo page: real benchmark histories, each with our chance and the engineers' verdict."""
import html
import json
import pathlib
import statistics

from .table import reasons

H = html.escape
CSS = """
:root{--ink:#10312a;--soft:#4d6b62;--paper:#edf5f1;--grid:#d3e4dc;--card:#fff;--before:#8aa39a;--after:#b3126b;--real:#0f6b4f;--noise:#7a5a00}
*{box-sizing:border-box}body{margin:0;color:var(--ink);font:16px/1.5 "Helvetica Neue",Arial,sans-serif;background:var(--paper) linear-gradient(var(--grid) 1px,transparent 1px) 0 0/100% 28px}
main{max-width:1160px;margin:0 auto;padding:40px 24px 64px}h1{font-size:clamp(32px,5.4vw,56px);line-height:1.02;letter-spacing:-.035em;margin:0 0 14px;max-width:14em;text-wrap:balance}
h2{font-size:26px;letter-spacing:-.02em;margin:0 0 8px}p{margin:0 0 12px;max-width:64ch}.lead{font-size:18px}.panel{background:var(--card);border:1px solid var(--grid);padding:24px 26px;margin-top:28px}
.bar{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin:26px 0 14px}button{font:inherit;font-weight:600;color:#fff;background:var(--ink);border:0;border-radius:4px;padding:11px 18px;min-height:44px;cursor:pointer}button:focus-visible{outline:3px solid var(--after);outline-offset:2px}
.key{font-size:14px;color:var(--soft)}.key i{display:inline-block;width:9px;height:9px;border-radius:50%;margin:0 6px 0 12px}
.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}.card{background:var(--card);border:1px solid var(--grid);padding:14px 16px 16px}.card h3{font-size:15px;margin:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card svg{display:block;width:100%;height:auto;margin:6px 0 10px}.ends{display:flex;justify-content:space-between;align-items:baseline;gap:10px;font-size:14px}.ends b{font-size:26px;letter-spacing:-.02em}
.said{font-weight:600;padding:2px 9px;border-radius:3px;color:#fff;white-space:nowrap}.said.r{background:var(--real)}.said.n{background:var(--noise)}.card ul{margin:8px 0 0;padding-left:17px;font-size:13.5px;color:var(--soft);line-height:1.4}
.meter{height:6px;background:var(--grid);margin:4px 0 0}.meter i{display:block;height:6px;background:var(--ink)}
body.hide .answer{visibility:hidden}
.rows{display:grid;grid-template-columns:minmax(0,19em) 1fr 3.6em;gap:9px 14px;align-items:center;font-size:15px;margin:18px 0 6px}.rows .t{height:20px;position:relative}.rows .t::after{content:'';position:absolute;left:50%;top:-5px;bottom:-5px;width:1px;background:var(--ink)}
.rows .t i{display:block;height:20px;background:var(--before);border-radius:0 4px 4px 0}.rows .me i{background:var(--after)}.rows .v{text-align:right;font-variant-numeric:tabular-nums}.rows .me{font-weight:600}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;margin-top:18px}.three b{display:block;font-size:36px;letter-spacing:-.03em;line-height:1.1}.three span{font-size:14px;color:var(--soft)}.note{font-size:14px;color:var(--soft)}
@media(max-width:820px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:560px){main{padding:26px 14px 44px}.grid,.three{grid-template-columns:minmax(0,1fr)}.panel{padding:18px 16px}.rows{grid-template-columns:1fr 3.4em;gap:2px 10px}.rows .n{grid-column:1/-1;padding-top:8px}.key i:first-child{margin-left:0}}
"""


def dots(s, step):
    runs, w, h = s["runs"], 330, 130
    every = sorted(v for r in runs for v in r)
    low, high = every[int(.02 * len(every))], every[min(len(every) - 1, int(.98 * len(every)))]
    pad = (high - low or abs(high) or 1) * .12
    low, high = low - pad, high + pad
    x = lambda i: 6 + (w - 12) * (i + .5) / len(runs)
    y = lambda v: h - 4 - (h - 8) * (min(max(v, low), high) - low) / (high - low)
    out = [f'<svg viewBox="0 0 {w} {h}" role=img aria-label="Timings before and after the alert">']
    edge = x(step.at) - (w - 12) / len(runs) / 2
    out.append(f'<line x1="{edge:.1f}" x2="{edge:.1f}" y1="0" y2="{h}" stroke="#10312a" stroke-dasharray="3 3"/>')
    for part, a, b in ((runs[max(0, step.at - 12):step.at], max(0, step.at - 12), step.at), (runs[step.at:step.at + 12], step.at, min(len(runs), step.at + 12))):
        m = y(statistics.median(v for r in part for v in r))
        out.append(f'<line x1="{x(a) - 3:.1f}" x2="{x(b - 1) + 3:.1f}" y1="{m:.1f}" y2="{m:.1f}" stroke="#10312a" stroke-width="2"/>')
    for i, r in enumerate(runs):
        c = "#8aa39a" if i < step.at else "#b3126b"
        out += [f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="2.3" fill="{c}" fill-opacity=".7"/>' for v in r]
    return "".join(out) + "</svg>"


def card(s, step):
    items = "".join(f"<li>{H(r)}</li>" for r in reasons(step))
    said = '<span class="said r">real</span>' if s["real"] else '<span class="said n">noise</span>'
    pc = f"{100 * step.chance:.0f}%"
    return (f'<article class=card><h3>{H(s["family"])}</h3>{dots(s, step)}<div class=answer><div class=ends><span><b>{pc}</b> chance it is real</span><span>Mozilla: {said}</span></div>'
            f'<div class=meter><i style="width:{pc}"></i></div><ul>{items}</ul></div></article>')


def build(got):
    r = json.loads(pathlib.Path(__file__).with_name("results.json").read_text())["slower"]
    names = {"slowproof": "slowproof", "earlier verdicts for the family": "Only the family's record", "tests of the family that moved": "Only tests of the family that moved",
             "number of alerts in the push": "Only how many tests moved", "Mozilla's own t value": "Mozilla's own score (t value)", "size of the change in percent": "Only the size of the change"}
    rows = "".join(f'<div class="n{" me" if k == "slowproof" else ""}">{H(v)}</div><div class="t{" me" if k == "slowproof" else ""}"><i style="width:{r["score"][k][0]}%"></i></div><div class=v>{r["score"][k][0]:.0f}%</div>' for k, v in names.items())
    v, bare = r["verdicts"], json.loads(pathlib.Path(__file__).with_name("lookback.json").read_text())["slower, slowproof given no record"]
    three = "".join(f'<div><b>{v[k]["really real"]:.0f}%</b><span>were real when it said "{k}" ({v[k]["alerts"]:,} alerts)</span></div>' for k in ("likely real", "unclear", "likely noise"))
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>slowproof</title><style>{CSS}</style>
<body><main><h1>The benchmark says slower. Is it?</h1>
<p class=lead>These are 12 real alerts from Firefox's speed tests, drawn at random. Higher dots mean more time. Mozilla's engineers checked each one and called it real or noise. slowproof gives the chance that it is real.</p>
<div class=bar><button id=b aria-pressed=false>Hide the answers and guess</button><span class=key><i style="background:var(--before)"></i>before<i style="background:var(--after)"></i>after the step</span></div>
<div class=grid>{''.join(card(s, st) for s, st in got)}</div>
<section class=panel><h2>Can it tell them apart?</h2><p>Take one real slowdown and one false alarm. How often does each method rank the real one higher? A coin toss gets 50%, the thin line.</p>
<div class=rows>{rows}</div>
<p class=note>{r['alerts']:,} later "slower" alerts from {r['pushes']} code changes, scored once. Every code change counts the same. slowproof's 95% interval is {r['score']['slowproof'][1]:.0f}% to {r['score']['slowproof'][2]:.0f}%. Its lead over the family's record alone is too small to be sure of. With no record to go on, slowproof falls to {bare:.0f}%.</p>
<div class=three>{three}</div></section>
<p class=note style="margin-top:18px">Data: Mozilla performance time series dataset, CC BY 4.0. Some very high or low dots are drawn at the edge.</p></main>
<script>const b=document.getElementById('b');b.onclick=()=>{{const h=document.body.classList.toggle('hide');b.setAttribute('aria-pressed',h);b.textContent=h?'Show the answers':'Hide the answers and guess'}}</script></body></html>"""
