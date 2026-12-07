"""Checks that the TikZ figures show the same results as the figures they replace.

Reads the drawings back (bar widths, dots, corners of the curves), turns the coordinates into values again and
compares them with paper/case_study.json, the file behind the earlier figures, and with the curves recomputed from
the runs the way make_paper_assets.py computes them. Usage: python3 check_tikz_figures.py
"""
import glob, json, math, os, re, statistics, sys
import make_paper_assets as M

stored = json.load(open(os.path.join(M.OUT, "case_study.json")))
fresh = M.build()
bad = []
def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + (" " + detail if detail and not ok else "")); bad.append(name) if not ok else None

check("the data behind the figures equals the stored case_study.json (every cell)", json.dumps(fresh["cells"], sort_keys=True) == json.dumps(stored["cells"], sort_keys=True))

# Figure 6
t = open(os.path.join(M.OUT, "fig_case_study.tikz")).read()
bars = [(c, float(a), float(b)) for c, a, b in re.findall(r"\\fill\[(blue!45|black!12|orange!50)\] \(([-\d.]+),[-\d.]+\) rectangle \(([-\d.]+),[-\d.]+\);", t)]
bars = bars[:-3]                                         # the last three are the swatches of the legend
labels = [int(v) for v in re.findall(r"text=black!80, font=\\scriptsize\] at \([-\d.]+,[-\d.]+\) \{(\d+)\};", t)]   # the numbers inside the bars
dots = [(float(x), float(y)) for x, y in re.findall(r"\\fill\[black!78\] \(([-\d.]+),([-\d.]+)\) circle", t)][:-1]   # last one is the legend's
medians = [float(x) for x in re.findall(r"\\draw\[black!30, line width=2.2pt\] \(([-\d.]+),", t)][:-1]
groups = [(label, M.VARIANTS) for _, label in M.MODELS] + [(M.NO_MODEL[1], M.NO_MODEL[2])]
value = lambda x: 3.3 + (x - 7.4) / 5.4 * (4.85 - 3.3)
exp_bars, exp_labels, exp_dots, exp_med = [], [], [], []
for label, variants in groups:
    for v, _ in variants:
        c = stored["cells"][f"{label}|60|{v}"]
        for key in ("better", "equal", "worse"):
            if c[key + "_pct"] > 0: exp_bars.append(c[key + "_pct"])
            if c[key + "_pct"] >= 7: exp_labels.append(int(f"{c[key + '_pct']:.0f}"))
        exp_dots += sorted(c["final_runs"]); exp_med.append(c["final_median"])
check(f"Figure 6: {len(exp_bars)} bar segments have the stored shares", len(bars) == len(exp_bars) and all(abs((b - a) / 6.0 * 100 - e) < 0.03 for (_, a, b), e in zip(bars, exp_bars)))
check(f"Figure 6: the {len(exp_labels)} numbers printed in the bars are the stored shares, rounded", labels == exp_labels, str(labels))
check(f"Figure 6: {len(exp_dots)} dots are the final values of the runs", len(dots) == len(exp_dots) and sorted(round(value(x), 2) for x, _ in dots) == sorted(round(v, 2) for v in exp_dots))
check(f"Figure 6: {len(exp_med)} median marks", len(medians) == len(exp_med) and all(abs(value(x) - e) < 0.002 for x, e in zip(medians, exp_med)))

# Figure 7
t = open(os.path.join(M.OUT, "fig_anytime.tikz")).read()
def curve_of(path, x0):
    """The staircase read back as the value after each number of evaluated candidates."""
    pts = [(float(a), float(b)) for a, b in re.findall(r"\(([-\d.]+),([-\d.]+)\)", path)]
    xs = [round(10 ** ((x - x0) / 7.2 * math.log10(5000))) for x, _ in pts]; ys = [3.2 + y / 3.6 * (4.85 - 3.2) for _, y in pts]
    out = {}
    for (xa, ya), (xb, yb) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        for i in range(xa, xb): out[i] = ya
        out[xb] = yb
    return out
gp = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(M.HERE, "runs/gp", "none_gp-GP-s*.json")))]
hand = [r["curve"] for r in M.load("runs/noLLM", M.NO_MODEL[0]) if r["variant"] == "M"]
draws = re.findall(r"\\draw\[([^\]]*)\] (\([^;]*);", t)
for col, (model, label) in enumerate(M.MODELS):
    x0 = col * 8.1
    def find(style):
        return [p for s, p in draws if s.startswith(style) and " -| " in p or (s.startswith(style) and p.count("(") > 2)][col]
    expect = {"genetic programming": ("black!80, line width=1.1pt", stored["gp"]["curve_median"]),
              "hand-written mutation": ("black!60, line width=0.8pt, densely dashed", [statistics.median(c[i] for c in hand) for i in range(60)])}
    runs = M.load("runs/ext60", model)
    for v, name in M.VARIANTS:
        curves = [r["curve"] for r in runs if r["variant"] == v]; steps = min(len(c) for c in curves)
        expect[name] = (make := __import__("make_tikz_figures")).PROMPT[v] + ", line width=1.2pt", [statistics.median(c[i] for c in curves) for i in range(steps)]
    for name, (style, curve) in expect.items():
        got = curve_of(find(style), x0)
        worst = max(abs(got[i + 1] - curve[i]) for i in range(len(curve)) if i + 1 in got)
        # a corner drawn at a rounded position can sit one candidate off where the axis is logarithmic and dense
        off = sum(1 for i in range(len(curve)) if abs(got.get(i + 1, curve[i]) - curve[i]) > 0.002)
        check(f"Figure 7, {label}, {name}: {len(curve)} points of the curve", off <= max(2, len(curve) // 200), f"{off} points differ, worst {worst:.3f}")
print("ALL THE SAME" if not bad else f"{len(bad)} CHECK(S) FAILED"); sys.exit(1 if bad else 0)
