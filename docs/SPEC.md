# slowproof: spec

**User.** Someone who gets an alert that a benchmark became slower and must decide whether to spend an afternoon on it.

**Done when**
1. Given a CSV of timings, it finds level changes and the run where each one starts. Steady noise and a single wild run raise nothing.
2. Each step gets a chance of being real, a verdict (likely real, unclear, likely noise) and reasons a person can check. The chance doesn't depend on the unit.
3. `slowproof check` handles tests where higher is better, earlier verdicts, and broken files with a plain message.
4. It is measured on later alerts that Mozilla's engineers judged, against simple rules, with every code change counting the same.
5. `slowproof demo` works offline and writes one page that also works on a phone.

**Not included.** Running benchmarks, finding the code change at fault, or proof: the answer is a chance.
