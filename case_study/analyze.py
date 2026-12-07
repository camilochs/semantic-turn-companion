"""Reads the finished runs of the case study and applies what PREREG.md fixed before they ran.

For each model: the excess reached by each variant (C, CS, CSR) after the last step on the training instances and on the
held-out ones, the comparison at equal calls (CSR after half the steps against C and CS after all of them), and the registered
rule for a difference: medians apart by more than the larger interquartile range, and a one-sided exact
permutation test on the finals with p <= 0.05 (statistic: difference of means, in the predicted
direction, every split of the pooled values). Also calls, tokens, cost, invalid and repaired proposals.

Usage: uv run --with "plotext<6" python analyze.py runs/study [--plots] [--runs=11,12,13] [--model=sonnet]
"""
from __future__ import annotations
import glob
import itertools
import json
import statistics
import sys

VARIANTS = ("C", "CS", "CSR")
ALPHA = next((float(a[8:]) for a in sys.argv if a.startswith("--alpha=")), 0.05)  # 0.025 for the ten-run analysis (PREREG.md)


def quartiles(xs):
    xs = sorted(xs)
    q = statistics.quantiles(xs, n=4, method="inclusive")
    return q[0], statistics.median(xs), q[2]


def perm_p(better, worse):
    """P(mean(worse') - mean(better') >= observed) over every split of the pooled values: lower is better."""
    pooled = list(better) + list(worse)
    n, m, whole = len(better), len(worse), sum(better) + sum(worse)
    observed = sum(worse) / m - sum(better) / n
    hits = total = 0
    for idx in itertools.combinations(range(n + m), n):  # sums, so that ten against ten (184,756 splits) stays quick
        a = sum(pooled[i] for i in idx)
        total += 1
        hits += ((whole - a) / m - a / n) >= observed - 1e-12
    return hits / total


def distinguishable(better, worse):
    q1b, mb, q3b = quartiles(better)
    q1w, mw, q3w = quartiles(worse)
    gap = mw - mb
    band = max(q3b - q1b, q3w - q1w)
    p = perm_p(better, worse)
    return {"median_gap": round(gap, 3), "band": round(band, 3), "p": round(p, 4), "difference": bool(gap > band and p <= ALPHA)}


def proposals(log):
    """Each step's proposal against the incumbent it was made from: shares better / equal / worse / invalid,
    and the losses of the worse ones. The log's "incumbent" is the one after the step, which is the one before
    it whenever the proposal was not accepted."""
    b = e = w = inv = 0
    losses = []
    for line in open(log):
        o = json.loads(line)
        if o["kind"] != "outcome":
            continue
        if not o["ok"]:
            inv += 1
        elif o["accepted"]:
            b += 1
        elif o["score"] - o["incumbent"] > 1e-9:
            w += 1
            losses.append(o["score"] - o["incumbent"])
        else:
            e += 1
    n = b + e + w + inv
    return {"better": b / n, "equal": e / n, "worse": w / n, "invalid": inv / n, "losses": losses}


def load(folder):
    runs = []
    for f in sorted(glob.glob(folder + "/*.json")):
        if not f.endswith(".failed.json"):
            runs.append({**json.load(open(f)), "proposals": proposals(f[:-5] + ".jsonl")})
    failed = [json.load(open(f)) for f in sorted(glob.glob(folder + "/*.failed.json"))]
    return runs, failed


def main():
    folder = sys.argv[1]
    runs, failed = load(folder)
    for arg in sys.argv:  # --runs=11,12,13 keeps only those run indices; --model=<text> only models whose name holds it
        if arg.startswith("--runs="):
            keep = {int(x) for x in arg[7:].split(",")}
            runs = [r for r in runs if r["seed"] in keep]
        if arg.startswith("--model="):
            runs = [r for r in runs if arg[8:] in r["model"]]
    out = {"folder": folder, "models": {}, "failed": failed}
    for model in sorted({r["model"] for r in runs}):
        rows = {v: sorted((r for r in runs if r["model"] == model and r["variant"] == v), key=lambda r: r["seed"]) for v in VARIANTS}
        planned = max(len(r["curve"]) for v in VARIANTS for r in rows[v])  # steps of the design (a capped run is shorter)
        m = {"runs": {v: len(rows[v]) for v in VARIANTS}, "steps": planned, "variants": {}, "tests": {}}
        print(f"\n== {model}   runs per variant: {m['runs']}")
        print(f"{'variant':8} {'train: q1 / median / q3':28} {'held out: median':17} {'at half the steps':18} {'calls':>6} {'tokens in+out':>16} {'USD':>7} {'invalid':>8} {'repaired':>9}")
        for v in VARIANTS:
            rs = rows[v]
            if not rs:
                continue
            train = [r["final_train"] for r in rs]
            test = [r["final_test"] for r in rs]
            half = [r["curve"][min(planned // 2, len(r["curve"])) - 1] for r in rs]
            q1, med, q3 = quartiles(train) if len(train) > 1 else (train[0],) * 3
            m["variants"][v] = {"train": train, "test": test, "half": half, "train_q": [q1, med, q3], "test_median": statistics.median(test),
                                "half_median": statistics.median(half), "calls": sum(r["calls"] for r in rs),
                                "tokens_in": sum(r["tokens_in"] for r in rs), "tokens_out": sum(r["tokens_out"] for r in rs),
                                "usd": round(sum(r["usd"] for r in rs), 3), "invalid": sum(r["invalid_steps"] for r in rs),
                                "repaired": sum(r["repaired_steps"] for r in rs), "curves": [r["curve"] for r in rs],
                                "share": {k: [r["proposals"][k] for r in rs] for k in ("better", "equal", "worse", "invalid")},
                                "losses": [x for r in rs for x in r["proposals"]["losses"]]}
            x = m["variants"][v]
            print(f"{v:8} {q1:6.2f} / {med:6.2f} / {q3:6.2f}%{'':7} {x['test_median']:6.2f}%{'':10} {x['half_median']:6.2f}%{'':11} {x['calls']:6d} {x['tokens_in']:8d}+{x['tokens_out']:<7d} {x['usd']:7.3f} {x['invalid']:8d} {x['repaired']:9d}")
        V = m["variants"]
        print("   each proposal against the heuristic it was made from (median of the runs; worse per run in brackets):")
        for v in VARIANTS:
            if v in V:
                sh = V[v]["share"]
                med = {k: 100 * statistics.median(sh[k]) for k in sh}
                loss = statistics.median(V[v]["losses"]) if V[v]["losses"] else float("nan")
                print(f"   {v:4} better {med['better']:3.0f}%  equal {med['equal']:3.0f}%  worse {med['worse']:3.0f}%  invalid {med['invalid']:3.0f}%   {[round(100 * x) for x in sh['worse']]}   median loss of a worse one {loss:.2f} points")
        if all(v in V and len(V[v]["train"]) >= 3 for v in VARIANTS):
            pct = lambda v: [100 * x for x in V[v]["share"]["worse"]]
            m["operator_tests"] = {
                "share of worse proposals: CS lower than C": distinguishable(pct("CS"), pct("C")),
                "share of worse proposals: CSR lower than CS": distinguishable(pct("CSR"), pct("CS")),
                "share of worse proposals: CSR lower than C": distinguishable(pct("CSR"), pct("C")),
            }
            for name, t in m["operator_tests"].items():
                print(f"   {name}: median gap {t['median_gap']:+.0f} points of share, band {t['band']:.0f}, p = {t['p']:.3f} -> {'DIFFERENCE' if t['difference'] else 'no distinguishable difference'}")
        if all(v in V and len(V[v]["train"]) >= 3 for v in VARIANTS):
            # the three registered comparisons, each in the direction that was predicted or its reverse
            m["tests"] = {
                "P1 scores add something (CS better than C, equal evaluations)": distinguishable(V["CS"]["train"], V["C"]["train"]),
                "P1 reverse (C better than CS)": distinguishable(V["C"]["train"], V["CS"]["train"]),
                "P2 reflection adds something (CSR better than CS, equal evaluations)": distinguishable(V["CSR"]["train"], V["CS"]["train"]),
                "P2 reverse (CS better than CSR)": distinguishable(V["CS"]["train"], V["CSR"]["train"]),
                f"P3 at equal calls (CSR after {planned // 2} steps better than CS after {planned})": distinguishable(V["CSR"]["half"], V["CS"]["train"]),
                f"P3 reverse (CS after {planned} better than CSR after {planned // 2})": distinguishable(V["CS"]["train"], V["CSR"]["half"]),
                "held out: CSR better than C": distinguishable(V["CSR"]["test"], V["C"]["test"]),
            }
            for name, t in m["tests"].items():
                print(f"   {name}: median gap {t['median_gap']:+.2f} points, band {t['band']:.2f}, p = {t['p']:.3f} -> {'DIFFERENCE' if t['difference'] else 'no distinguishable difference'}")
        out["models"][model] = m
    total = sum(v["usd"] for m in out["models"].values() for v in m["variants"].values())
    print(f"\nreference: first fit 4.75%, best fit 4.41% (training instances); spent {total:.2f} USD; failed runs: {len(failed)}")
    for f in failed:
        print(f"   FAILED {f['model']} {f['variant']} seed {f['seed']} at step {f['failed_at_step']}: {f['error'][:140]}")
    json.dump(out, open(folder.rstrip("/") + "-results.json", "w"), indent=1)

    if "--plots" in sys.argv:
        import plotext as plt
        marks = {"C": ("•", 245), "CS": ("░", 208), "CSR": ("█", 37)}
        for model, m in out["models"].items():
            plt.clear_figure(); plt.theme("clear"); plt.plotsize(None, 16)
            for v in VARIANTS:
                if v not in m["variants"]:
                    continue
                curves = m["variants"][v]["curves"]
                steps = min(len(c) for c in curves)
                med = [statistics.median(c[i] for c in curves) for i in range(steps)]
                plt.plot(list(range(1, steps + 1)), med, label=f"{v} (median of {len(curves)})", marker=marks[v][0], color=marks[v][1])
            plt.title(f"{model.split(':')[1][:40]}: % bins above the bound")
            plt.xlabel("evaluated candidates"); plt.ylabel("excess %")
            plt.show()


if __name__ == "__main__":
    main()
