"""The two figures of the case study as TikZ, drawn from the same runs as make_paper_assets.py.

Plain TikZ, no plotting package: every coordinate is computed here, so the paper's source holds the drawing and
the numbers still come from one place. Colours follow the paper's own figures: in the decision guide the Symbolic
channel is green, the Numeric one cyan and the Linguistic one purple, so the prompt with the candidate alone is
green, the one that adds scores cyan and the one that adds a reflection purple.

Usage: python3 make_tikz_figures.py      (writes paper/fig_case_study.tikz and paper/fig_anytime.tikz)
"""
import glob, json, math, os, statistics
import make_paper_assets as M

OUT = M.OUT
BETTER, EQUAL, WORSE = "blue!45", "black!12", "orange!50"
PROMPT = {"C": "green!55!black", "CS": "cyan!75!black", "CSR": "purple!75"}
f = lambda v: f"{v:.3f}".rstrip("0").rstrip(".")


def case_study(data):
    bw, bx0 = 6.0, 0.0            # bar panel: width in cm, left edge
    dw, dx0 = 5.4, 7.4            # dot panel
    lo, hi = 3.3, 4.85            # range of the dot panel
    dx = lambda v: dx0 + (v - lo) / (hi - lo) * dw
    row_h, gap = 0.5, 1.15
    groups = [(label, M.VARIANTS, "prompt") for _, label in M.MODELS] + [(M.NO_MODEL[1], M.NO_MODEL[2], "operator")]
    out = ["\\begin{tikzpicture}[font=\\footnotesize, x=1cm, y=1cm]"]
    y = 0.0
    tops = []
    for label, variants, unit in groups:
        runs = data["cells"][f"{label}|60|{variants[0][0]}"]["runs"]
        out.append(f" \\node[anchor=west, font=\\footnotesize\\bfseries, text=black!75] at ({f(bx0 - 0.05)},{f(y + 0.42)}) {{{label}, {runs} runs per {unit}}};")
        top = y
        for k, (v, name) in enumerate(variants):
            yc = y - k * row_h
            c = data["cells"][f"{label}|60|{v}"]
            out.append(f" \\node[anchor=east] at ({f(bx0 - 0.15)},{f(yc)}) {{{name}}};")
            left = bx0
            for key, colour in (("better", BETTER), ("equal", EQUAL), ("worse", WORSE)):
                w = c[key + "_pct"] / 100 * bw
                if w > 0:
                    out.append(f" \\fill[{colour}] ({f(left)},{f(yc - 0.17)}) rectangle ({f(left + w)},{f(yc + 0.17)});")
                    if c[key + "_pct"] >= 7:
                        out.append(f" \\node[text=black!80, font=\\scriptsize] at ({f(left + w / 2)},{f(yc)}) {{{c[key + '_pct']:.0f}}};")
                left += w
            out.append(f" \\draw[black!30, line width=2.2pt] ({f(dx(c['final_median']))},{f(yc - 0.19)}) -- ({f(dx(c['final_median']))},{f(yc + 0.19)});")
            ties = {}
            for x in c["final_runs"]:
                ties.setdefault(x, []).append(x)
            for x, same in ties.items():
                step = min(0.075, 0.34 / len(same))
                for i in range(len(same)):
                    out.append(f" \\fill[black!78] ({f(dx(x))},{f(yc + (i - (len(same) - 1) / 2) * step)}) circle (1.15pt);")
        bottom = y - (len(variants) - 1) * row_h - 0.33
        for t in (0, 25, 50, 75, 100):
            out.append(f" \\node[anchor=north, text=black!70, font=\\scriptsize] at ({f(bx0 + t / 100 * bw)},{f(bottom)}) {{{t}}};")
        out.append(f" \\draw[black!35] ({f(dx0)},{f(bottom)}) -- ({f(dx0 + dw)},{f(bottom)});")
        for t in (3.5, 3.75, 4.0, 4.25, 4.5, 4.75):
            out.append(f" \\draw[black!10] ({f(dx(t))},{f(bottom)}) -- ({f(dx(t))},{f(top + 0.3)});")
            out.append(f" \\node[anchor=north, text=black!70, font=\\scriptsize] at ({f(dx(t))},{f(bottom)}) {{{t:.2f}}};")
        for x in (M.BEST_FIT, M.FIRST_FIT):
            out.append(f" \\draw[black!50, dashed] ({f(dx(x))},{f(bottom)}) -- ({f(dx(x))},{f(top + 0.3)});")
        tops.append(top)
        y = bottom - gap
    last_bottom = y + gap
    out.append(f" \\node[anchor=north, text=black!75] at ({f(bx0 + bw / 2)},{f(last_bottom - 0.38)}) {{proposals (\\%), against their parent heuristic}};")
    out.append(f" \\node[anchor=north, text=black!75] at ({f(dx0 + dw / 2)},{f(last_bottom - 0.38)}) {{final heuristic: bins above the lower bound (\\%)}};")
    ly = tops[0] + 1.0
    x = bx0
    for name, colour in (("better", BETTER), ("equal", EQUAL), ("worse", WORSE)):
        out.append(f" \\fill[{colour}] ({f(x)},{f(ly - 0.09)}) rectangle ({f(x + 0.3)},{f(ly + 0.09)}); \\node[anchor=west] at ({f(x + 0.33)},{f(ly)}) {{{name}}};")
        x += 1.45
    out.append(f" \\fill[black!78] ({f(dx0 + 0.1)},{f(ly)}) circle (1.15pt); \\node[anchor=west] at ({f(dx0 + 0.2)},{f(ly)}) {{one run}};")
    out.append(f" \\draw[black!30, line width=2.2pt] ({f(dx0 + 1.6)},{f(ly - 0.1)}) -- ({f(dx0 + 1.6)},{f(ly + 0.1)}); \\node[anchor=west] at ({f(dx0 + 1.7)},{f(ly)}) {{median}};")
    out.append(f" \\node[anchor=south, text=black!60, font=\\scriptsize] at ({f(dx(M.BEST_FIT))},{f(tops[0] + 0.3)}) {{best fit}};")
    out.append(f" \\node[anchor=south, text=black!60, font=\\scriptsize] at ({f(dx(M.FIRST_FIT))},{f(tops[0] + 0.3)}) {{first fit}};")
    out.append(f" \\draw[black!50, -stealth] ({f(dx(3.6))},{f(tops[0] + 0.42)}) -- ({f(dx(3.36))},{f(tops[0] + 0.42)}) node[midway, above, text=black!60, font=\\scriptsize] {{better}};")
    out.append("\\end{tikzpicture}")
    return "\n".join(out) + "\n"


def stairs(curve, px, py):
    """A best-so-far curve as a staircase path: one corner per change of value."""
    pts = [(1, curve[0])]
    for i in range(1, len(curve)):
        if curve[i] != curve[i - 1]:
            pts.append((i + 1, curve[i]))
    path = f"({f(px(1))},{f(py(curve[0]))})"
    for x, v in pts[1:]:
        path += f" -| ({f(px(x))},{f(py(v))})"
    return path + f" -- ({f(px(len(curve)))},{f(py(curve[-1]))})"


def anytime(data):
    pw, ph, gapx = 7.2, 3.6, 0.9
    ylo, yhi = 3.2, 4.85
    gp = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(M.HERE, "runs/gp", "none_gp-GP-s*.json")))]
    hand = [r["curve"] for r in M.load("runs/noLLM", M.NO_MODEL[0]) if r["variant"] == "M"]
    n = len(gp[0]["curve"])
    q = lambda frac: [sorted(r["curve"][i] for r in gp)[int(frac * (len(gp) - 1))] for i in range(n)]
    q1, q3 = q(0.25), q(0.75)
    out = ["\\begin{tikzpicture}[font=\\footnotesize, x=1cm, y=1cm, line join=round]"]
    for col, (model, label) in enumerate(M.MODELS):
        x0 = col * (pw + gapx)
        px = lambda v, x0=x0: x0 + math.log10(v) / math.log10(5000) * pw
        py = lambda v: (v - ylo) / (yhi - ylo) * ph
        for t in (3.2, 3.6, 4.0, 4.4, 4.8):
            out.append(f" \\draw[black!10] ({f(x0)},{f(py(t))}) -- ({f(x0 + pw)},{f(py(t))});")
            if col == 0:
                out.append(f" \\node[anchor=east, text=black!70, font=\\scriptsize] at ({f(x0 - 0.05)},{f(py(t))}) {{{t:.1f}}};")
        out.append(f" \\draw[black!20] ({f(px(60))},0) -- ({f(px(60))},{f(ph)});")
        up = stairs(q3, px, py)
        down = stairs(q1, px, py).split(" ")
        # the band: along the upper quartile, back along the lower one
        back = []
        pts = [(1, q1[0])] + [(i + 1, q1[i]) for i in range(1, n) if q1[i] != q1[i - 1]] + [(n, q1[-1])]
        for (xa, va), (xb, vb) in zip(reversed(pts[1:]), reversed(pts[:-1])):
            back.append(f"({f(px(xa))},{f(py(va))}) -- ({f(px(xa))},{f(py(vb))})")
        out.append(f" \\fill[black!10] {up} -- " + " -- ".join(back) + f" -- ({f(px(1))},{f(py(q1[0]))}) -- cycle;")
        out.append(f" \\draw[black!45, dashed] ({f(x0)},{f(py(M.BEST_FIT))}) -- ({f(x0 + pw)},{f(py(M.BEST_FIT))});")
        out.append(f" \\draw[black!80, line width=1.1pt] {stairs(data['gp']['curve_median'], px, py)};")
        out.append(f" \\draw[black!60, line width=0.8pt, densely dashed] {stairs([statistics.median(c[i] for c in hand) for i in range(60)], px, py)};")
        runs = M.load("runs/ext60", model)
        for v, _ in M.VARIANTS:
            curves = [r["curve"] for r in runs if r["variant"] == v]
            steps = min(len(c) for c in curves)
            out.append(f" \\draw[{PROMPT[v]}, line width=1.2pt] {stairs([statistics.median(c[i] for c in curves) for i in range(steps)], px, py)};")
        out.append(f" \\draw[black!45] ({f(x0)},0) -- ({f(x0 + pw)},0);")
        for t, text in ((1, "1"), (10, "10"), (60, "60"), (500, "500"), (5000, "5,000")):
            out.append(f" \\draw[black!45] ({f(px(t))},0) -- ({f(px(t))},-0.06); \\node[anchor=north, text=black!70, font=\\scriptsize] at ({f(px(t))},-0.08) {{{text}}};")
        out.append(f" \\node[anchor=north, text=black!75] at ({f(x0 + pw / 2)},-0.45) {{evaluated candidates}};")
        out.append(f" \\node[anchor=south west, font=\\footnotesize\\bfseries, text=black!75] at ({f(x0)},{f(ph + 0.02)}) {{{label}}};")
        out.append(f" \\node[anchor=south west, text=black!60, font=\\scriptsize] at ({f(x0 + 0.05)},{f(py(M.BEST_FIT))}) {{best fit}};")
        out.append(f" \\node[anchor=north east, text=black!70, font=\\scriptsize] at ({f(x0 + pw - 0.05)},{f(py(data['gp']['curve_median'][-1]) + 0.32)}) {{genetic programming}};")
    out.append(f" \\node[rotate=90, anchor=south, text=black!75] at (-0.85,{f(ph / 2)}) {{best excess so far (\\%), median of the runs}};")
    ly = ph + 0.8          # the legend: the three prompts and the search without a model; genetic programming is named in the panels
    items = [(PROMPT[v] + ", line width=1.2pt", name) for v, name in M.VARIANTS] + [("black!60, line width=0.8pt, densely dashed", "hand-written mutation")]
    x = 0.0
    for style, name in items:
        out.append(f" \\draw[{style}] ({f(x)},{f(ly)}) -- ({f(x + 0.6)},{f(ly)}); \\node[anchor=west] at ({f(x + 0.65)},{f(ly)}) {{{name}}};")
        x += 0.9 + 0.16 * len(name)
    out.append("\\end{tikzpicture}")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    data = M.build()
    for name, text in (("fig_case_study.tikz", case_study(data)), ("fig_anytime.tikz", anytime(data))):
        assert "->" not in text and "%" not in text.replace("\\%", "")
        open(os.path.join(OUT, name), "w").write(text)
        print(name, len(text.splitlines()), "lines,", len(text), "characters")
