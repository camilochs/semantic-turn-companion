"""The one registered look of the 60-step extension (PREREG.md, "Pause rule for the extension").

For one model, when runs 11 to 13 of each variant have finished: the median excess of each variant after 60 steps.
If the three medians lie within 0.15 points of each other, the model's remaining runs are to be stopped (futility).

Usage: python3 look.py runs/ext60 <file prefix of the model, e.g. openai_gpt-6.2-sol>
"""
import json
import statistics
import sys

folder, prefix = sys.argv[1:3]
LOOK_RUNS = (11, 12, 13)
WITHIN = 0.15

medians = {}
for v in ("C", "CS", "CSR"):
    finals, tests, steps, usd = [], [], [], 0.0
    for s in LOOK_RUNS:
        r = json.load(open(f"{folder}/{prefix}-{v}-s{s}.json"))
        finals.append(r["final_train"]); tests.append(r["final_test"]); steps.append(len(r["curve"])); usd += r["usd"]
    medians[v] = statistics.median(finals)
    print(f"{v:4} after 60 steps: {' '.join(f'{x:.2f}' for x in sorted(finals))}  median {medians[v]:.2f}%   held out median {statistics.median(tests):.2f}%   steps run {steps}   {usd:.2f} USD")
spread = max(medians.values()) - min(medians.values())
verdict = "STOP the remaining runs (futility)" if spread <= WITHIN else "COMPLETE the five runs"
print(f"largest gap between medians: {spread:.3f} points (rule: stop if <= {WITHIN}) -> {verdict}")
