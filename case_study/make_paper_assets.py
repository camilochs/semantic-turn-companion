"""Builds what the paper shows of the case study from the run files, so that every number has one source.

Writes, in paper/: case_study.json (every figure the section quotes), fig_case_study.pdf, table_case_study.tex.
Usage: uv run --with matplotlib python make_paper_assets.py
"""
from __future__ import annotations
import glob
import json
import os
import random
import statistics

import task
from analyze import perm_p, proposals

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "paper")
MODELS = [("openai:gpt-6.2-sol", "GPT-6.2 Sol"), ("anthropic:claude-sonnet-5-5", "Claude Sonnet 5.5")]
VARIANTS = [("C", "candidate alone"), ("CS", "+ scores"), ("CSR", "+ scores and reflection")]
STUDIES = [("runs/study", 20), ("runs/ext60", 60)]
NO_MODEL = ("none:handwritten", "No model", [("M", "hand-written mutation"), ("R", "random sampling")])  # baseline.py, runs/noLLM
# percent of bins above the lower bound on the training instances, computed and not typed: 4.75 and 4.41
FIRST_FIT = task.evaluate(task.FIRST_FIT.strip())["score"]
BEST_FIT = task.evaluate(task.BEST_FIT.strip())["score"]
HELD_OUT = {"first_fit": task.evaluate(task.FIRST_FIT.strip(), task.TEST_SEEDS)["score"],
            "best_fit": task.evaluate(task.BEST_FIT.strip(), task.TEST_SEEDS)["score"]}


PRICE = {"openai": (2.0, 10.0), "anthropic": (2.0, 10.0)}  # USD per million tokens in and out, as in run.py


def trace(log):
    """Per step: what the run had spent after the step (USD), its incumbent after the step, and the excess of
    the step's proposal (None when it was invalid)."""
    price_in, price_out = PRICE["openai" if "openai" in os.path.basename(log) else "anthropic"]
    spent, steps = 0.0, {}
    for line in open(log):
        r = json.loads(line)
        if r["kind"] == "outcome":
            steps[r["step"]] = (spent, r["incumbent"], r["score"] if r["ok"] else None)
        else:
            spent += (r["in"] * price_in + r["out"] * price_out) / 1e6
    return [steps[k] for k in sorted(steps)]


def at_budget(tr, usd):
    """The incumbent's excess and the steps finished when the run had spent `usd`."""
    excess, done = FIRST_FIT, 0
    for spent, incumbent, _ in tr:
        if spent > usd + 1e-12:
            break
        excess, done = incumbent, done + 1
    return excess, done


def median_gap(a, b, draws=10000, seed=1):
    """Median of b minus median of a, with a 95% percentile bootstrap interval over the runs."""
    rng = random.Random(seed)
    boot = sorted(statistics.median(rng.choices(b, k=len(b))) - statistics.median(rng.choices(a, k=len(a))) for _ in range(draws))
    return [round(statistics.median(b) - statistics.median(a), 2), round(boot[int(0.025 * draws)], 2), round(boot[int(0.975 * draws) - 1], 2)]


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0.0] * len(ps); worst = 0.0
    for rank, i in enumerate(order):
        worst = max(worst, min(1.0, (len(ps) - rank) * ps[i])); out[i] = round(worst, 4)
    return out


def load(folder, model):
    stem = model.replace(":", "_").replace("/", "_")
    runs = []
    for f in sorted(glob.glob(os.path.join(HERE, folder, stem + "-*.json"))):
        if f.endswith(".failed.json"):
            continue
        r = json.load(open(f))
        runs.append({**r, "proposals": proposals(f[:-5] + ".jsonl"), "trace": trace(f[:-5] + ".jsonl")})
    return runs


def cell(runs):
    n_steps = [len(r["curve"]) for r in runs]
    total = sum(n_steps)
    share = lambda k: 100 * sum(r["proposals"][k] * len(r["curve"]) for r in runs) / total  # pooled over proposals
    per_run_worse = sorted(100 * r["proposals"]["worse"] for r in runs)
    finals = sorted(r["final_train"] for r in runs)
    losses = [x for r in runs for x in r["proposals"]["losses"]]
    scores = [x for r in runs for _, _, x in r["trace"] if x is not None]  # every valid proposal, whatever its parent
    return {
        "runs": len(runs), "proposals": total,
        "final_runs": [round(x, 2) for x in finals], "final_median": round(statistics.median(finals), 2),
        "final_min": round(finals[0], 2), "final_max": round(finals[-1], 2),
        "held_out_median": round(statistics.median(r["final_test"] for r in runs), 2),
        "below_best_fit": sum(1 for x in finals if x < BEST_FIT - 1e-9),
        "worse_pct": round(share("worse"), 1), "equal_pct": round(share("equal"), 1),
        "better_pct": round(share("better"), 1), "invalid_pct": round(share("invalid"), 1),
        "worse_runs": [round(x) for x in per_run_worse],
        "beats_best_fit_pct": round(100 * sum(1 for x in scores if x < BEST_FIT - 1e-9) / len(scores), 1),
        "equals_best_fit_pct": round(100 * sum(1 for x in scores if abs(x - BEST_FIT) <= 1e-9) / len(scores), 1),
        "proposal_median": round(statistics.median(scores), 2),
        "steps_runs": sorted(n_steps),
        "loss_median": round(statistics.median(losses), 2) if losses else None,
        "accepted_median": statistics.median(r.get("accepted_steps", 0) for r in runs),
        "repaired_steps": sum(r.get("repaired_steps", 0) for r in runs), "invalid_steps": sum(r.get("invalid_steps", 0) for r in runs),
        "calls_per_run": round(statistics.mean(r["calls"] for r in runs), 1),
        "usd_per_run": round(statistics.mean(r["usd"] for r in runs), 3),
        "tokens_in_per_run": round(statistics.mean(r["tokens_in"] for r in runs)),
        "tokens_out_per_run": round(statistics.mean(r["tokens_out"] for r in runs)),
    }


def build():
    data = {"first_fit": round(FIRST_FIT, 2), "best_fit": round(BEST_FIT, 2),
            "held_out": {k: round(v, 2) for k, v in HELD_OUT.items()}, "cells": {}, "tests": {}}
    for folder, steps in STUDIES:
        for model, label in MODELS:
            by = {v: [r for r in load(folder, model) if r["variant"] == v] for v, _ in VARIANTS}
            for v, _ in VARIANTS:
                data["cells"][f"{label}|{steps}|{v}"] = cell(by[v])
            worse = {v: [100 * r["proposals"]["worse"] for r in by[v]] for v in by}
            final = {v: [r["final_train"] for r in by[v]] for v in by}
            if steps == 60:
                usd = statistics.median(r["trace"][-1][0] for r in by["C"])  # what a candidate-alone run costs
                reached = {v: [at_budget(r["trace"], usd) for r in by[v]] for v in by}
                half = [r["trace"][min(30, len(r["trace"])) - 1][1] for r in by["CSR"]]
                data.setdefault("matched", {})[label] = {
                    "usd": round(usd, 2),
                    "excess_median": {v: round(statistics.median(e for e, _ in reached[v]), 2) for v in by},
                    "steps_median": {v: statistics.median(n for _, n in reached[v]) for v in by},
                    "p_c_below_cs": round(perm_p([e for e, _ in reached["C"]], [e for e, _ in reached["CS"]]), 4),
                    "p_c_below_csr": round(perm_p([e for e, _ in reached["C"]], [e for e, _ in reached["CSR"]]), 4),
                    "equal_calls": {"csr_30_median": round(statistics.median(half), 2),
                                    "p_csr30_below_cs60": round(perm_p(half, final["CS"]), 4),
                                    "p_cs60_below_csr30": round(perm_p(final["CS"], half), 4)},
                    "final_gap": {"CS minus C": median_gap(final["C"], final["CS"]), "CSR minus CS": median_gap(final["CS"], final["CSR"]),
                                  "CSR minus C": median_gap(final["C"], final["CSR"])},
                    "holm_worse": dict(zip(("CS below C", "CSR below C", "CSR below CS"),
                                           holm([perm_p(worse["CS"], worse["C"]), perm_p(worse["CSR"], worse["C"]), perm_p(worse["CSR"], worse["CS"])]))),
                }
            data["tests"][f"{label}|{steps}"] = {
                # one-sided exact permutation tests on per-run values (first named is the lower one)
                "worse: CS below C": round(perm_p(worse["CS"], worse["C"]), 4),
                "worse: CSR below C": round(perm_p(worse["CSR"], worse["C"]), 4),
                "worse: CSR below CS": round(perm_p(worse["CSR"], worse["CS"]), 4),
                "final: CS below C": round(perm_p(final["CS"], final["C"]), 4),
                "final: CSR below CS": round(perm_p(final["CSR"], final["CS"]), 4),
                "final: CS below CSR": round(perm_p(final["CS"], final["CSR"]), 4),
                "final: C below CS": round(perm_p(final["C"], final["CS"]), 4),
                "final: C below CSR": round(perm_p(final["C"], final["CSR"]), 4),
                "final: CSR below C": round(perm_p(final["CSR"], final["C"]), 4),
            }
    # sensitivity: the model that received a second batch of runs, on its first batch alone (runs 11 to 15)
    first = {v: [r for r in load("runs/ext60", MODELS[0][0]) if r["variant"] == v and r["seed"] <= 15] for v, _ in VARIANTS}
    f_final = {v: [r["final_train"] for r in first[v]] for v in first}
    f_worse = {v: [100 * r["proposals"]["worse"] for r in first[v]] for v in first}
    data["first_five"] = {
        "runs": {v: len(first[v]) for v in first},
        "final_median": {v: round(statistics.median(f_final[v]), 2) for v in first},
        "worse_pct": {v: round(statistics.mean(f_worse[v]), 0) for v in first},
        "p_final_min": round(min(perm_p(f_final[a], f_final[b]) for a in first for b in first if a != b), 3),
        "p_worse_cs_below_c": round(perm_p(f_worse["CS"], f_worse["C"]), 4),
        "p_worse_csr_below_c": round(perm_p(f_worse["CSR"], f_worse["C"]), 4),
    }
    # the same loop without a model (baseline.py): cells, and each prompt's final excess against arm M
    _, none, arms = NO_MODEL
    base = {v: [r for r in load("runs/noLLM", NO_MODEL[0]) if r["variant"] == v] for v, _ in arms}
    for v, _ in arms:
        data["cells"][f"{none}|60|{v}"] = cell(base[v])
    m_final = [r["final_train"] for r in base["M"]]
    data["baseline"] = {"p_R_below_M": round(perm_p([r["final_train"] for r in base["R"]], m_final), 4)}
    for model, label in MODELS:
        runs = load("runs/ext60", model)
        for v, _ in VARIANTS:
            final = [r["final_train"] for r in runs if r["variant"] == v]
            data["baseline"][f"{label}|{v}"] = {"p_below_M": round(perm_p(final, m_final), 4), "gap": median_gap(final, m_final)}
    # the generation hyper-heuristic with genetic programming (gp.py): anytime values and evaluations to a target
    gp = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "runs/gp", "none_gp-GP-s*.json")))]
    if gp:
        at = lambda r, n: r["curve"][min(n, len(r["curve"])) - 1]
        def reach(r, target):  # first evaluation at which the best so far is at or below the target
            return next((i + 1 for i, x in enumerate(r["curve"]) if x <= target + 1e-9), None)
        targets = {"best fit": BEST_FIT}
        for _, label in MODELS:
            for v, _ in VARIANTS:
                targets[f"{label}|{v}"] = data["cells"][f"{label}|60|{v}"]["final_median"]
        finals = sorted(r["final_train"] for r in gp)
        data["gp"] = {
            "runs": len(gp), "evaluations": gp[0]["evaluations"],
            "at": {str(n): {"median": round(statistics.median(at(r, n) for r in gp), 2), "min": round(min(at(r, n) for r in gp), 2),
                            "max": round(max(at(r, n) for r in gp), 2)} for n in (60, 500, 1000, 5000)},
            "final_runs": [round(x, 2) for x in finals], "held_out_median": round(statistics.median(r["final_test"] for r in gp), 2),
            "held_out_runs": sorted(round(r["final_test"], 2) for r in gp),
            "reach": {k: {"runs_reaching": sum(1 for r in gp if reach(r, t) is not None),
                          "median_evaluations": (statistics.median(sorted(reach(r, t) or 10 ** 9 for r in gp)) if sum(1 for r in gp if reach(r, t) is not None) > len(gp) / 2 else None),
                          "target": round(t, 2)} for k, t in targets.items()},
            "p_gp_below": {f"{label}|{v}": round(perm_p(finals, [r["final_train"] for r in load("runs/ext60", model) if r["variant"] == v]), 4)
                           for model, label in MODELS for v, _ in VARIANTS},
            "curve_median": [round(statistics.median(r["curve"][i] for r in gp), 3) for i in range(len(gp[0]["curve"]))],
        }
    return data


def anytime(data, path):
    """The best excess so far against the number of evaluated candidates: every arm on one axis."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
    colours = {"C": "#0072B2", "CS": "#E69F00", "CSR": "#009E73"}
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.7), sharey=True, gridspec_kw={"wspace": 0.08})
    gp = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "runs/gp", "none_gp-GP-s*.json")))]
    hand = [r["curve"] for r in load("runs/noLLM", NO_MODEL[0]) if r["variant"] == "M"]
    for ax, (model, label) in zip(axes, MODELS):
        if gp:
            n = len(gp[0]["curve"]); xs = list(range(1, n + 1))
            q = lambda f: [sorted(r["curve"][i] for r in gp)[int(f * (len(gp) - 1))] for i in range(n)]
            ax.fill_between(xs, q(0.25), q(0.75), color="#999999", alpha=0.25, linewidth=0)
            ax.plot(xs, data["gp"]["curve_median"], color="#333333", linewidth=1.6)
            ax.text(n * 0.93, data["gp"]["curve_median"][-1] - 0.035, "genetic programming", ha="right", va="top", fontsize=7, color="#333333")
        ax.plot(range(1, 61), [statistics.median(c[i] for c in hand) for i in range(60)], color="#333333", linewidth=1.2, linestyle=(0, (2, 2)))
        runs = load("runs/ext60", model)
        for v, name in VARIANTS:
            curves = [r["curve"] for r in runs if r["variant"] == v]
            steps = min(len(c) for c in curves)
            ax.plot(range(1, steps + 1), [statistics.median(c[i] for c in curves) for i in range(steps)], color=colours[v], linewidth=1.8)
        ax.axhline(BEST_FIT, color="#888888", linewidth=0.8, linestyle=(0, (3, 2)))
        ax.axvline(60, color="#BBBBBB", linewidth=0.8)
        ax.set_xscale("log"); ax.set_xlim(1, 5000); ax.set_xticks([1, 10, 60, 500, 5000]); ax.set_xticklabels(["1", "10", "60", "500", "5,000"])
        ax.set_title(label, loc="left", fontsize=8.5, pad=6); ax.set_xlabel("evaluated candidates"); ax.grid(axis="y", color="#E3E3E3", linewidth=0.5)
        ax.tick_params(length=2)
    axes[0].set_ylabel("best excess so far (%), median of the runs")
    axes[0].text(1.15, BEST_FIT + 0.012, "best fit", fontsize=7, color="#555555", va="bottom")
    handles = [plt.Line2D([], [], color=colours[v], linewidth=1.8) for v, _ in VARIANTS] + [plt.Line2D([], [], color="#333333", linewidth=1.2, linestyle=(0, (2, 2))), plt.Line2D([], [], color="#333333", linewidth=1.6)]
    fig.legend(handles, [n for _, n in VARIANTS] + ["hand-written mutation, one incumbent", "genetic programming, population of 50"], ncol=3, frameon=False, loc="upper left", bbox_to_anchor=(0.06, 1.16), fontsize=7.5, handlelength=1.6, columnspacing=1.4)
    fig.savefig(path, bbox_inches="tight"); fig.savefig(path.replace(".pdf", ".png"), dpi=200, bbox_inches="tight")


def table(data):
    rows = []
    for model, label in MODELS:
        for _, steps in STUDIES:
            for i, (v, name) in enumerate(VARIANTS):
                c = data["cells"][f"{label}|{steps}|{v}"]
                first = f"{label} & {steps}" if i == 0 else " & "
                rows.append(f"{first} & {name} & {c['runs']} & {c['final_median']:.2f} [{c['final_min']:.2f}, {c['final_max']:.2f}] & "
                            f"{c['held_out_median']:.2f} & {c['worse_pct']:.0f} / {c['equal_pct']:.0f} / {c['better_pct']:.0f} & "
                            f"{c['accepted_median']:g} & {c['calls_per_run']:.0f} & {c['usd_per_run']:.2f} \\\\")
            rows.append("\\midrule")
    for i, (v, name) in enumerate(NO_MODEL[2]):
        c = data["cells"][f"{NO_MODEL[1]}|60|{v}"]
        rows.append(f"{'No model & 60' if i == 0 else ' & '} & {name} & {c['runs']} & {c['final_median']:.2f} [{c['final_min']:.2f}, {c['final_max']:.2f}] & "
                    f"{c['held_out_median']:.2f} & {c['worse_pct']:.0f} / {c['equal_pct']:.0f} / {c['better_pct']:.0f} & "
                    f"{c['accepted_median']:g} & 0 & 0.00 \\\\")
    if "gp" in data:
        g = data["gp"]
        rows.append(f" & {g['evaluations']:,} & genetic programming, population of 50 & {g['runs']} & {g['at']['5000']['median']:.2f} [{g['at']['5000']['min']:.2f}, {g['at']['5000']['max']:.2f}] & "
                    f"{g['held_out_median']:.2f} & -- & -- & 0 & 0.00 \\\\")
    head = ("Model & Steps & Prompt & Runs & Final excess (\\%) & Held out (\\%) & Worse / equal / better (\\%) & "
            "Accepted & Calls & USD \\\\")
    return "\\begin{tabular}{llllllllll}\n\\toprule\n" + head + "\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n"


def figure(data, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False,
                         "pdf.fonttype": 42})
    ink, grid = "#222222", "#DDDDDD"
    col = {"better": "#0072B2", "equal": "#C9C9C9", "worse": "#E69F00"}
    fig, axes = plt.subplots(3, 2, figsize=(7.2, 4.9), gridspec_kw={"width_ratios": [1.1, 1], "height_ratios": [3, 3, 2.2], "hspace": 0.75, "wspace": 0.16})
    groups = [(label, VARIANTS, "prompt") for _, label in MODELS] + [(NO_MODEL[1], NO_MODEL[2], "operator")]
    for row, (label, variants, unit) in enumerate(groups):
        a, b = axes[row]
        ys = list(range(len(variants) - 1, -1, -1))
        top = len(variants) - 0.4
        for y, (v, name) in zip(ys, variants):
            c = data["cells"][f"{label}|60|{v}"]
            left = 0
            for k in ("better", "equal", "worse"):
                w = c[k + "_pct"]
                a.barh(y, w, left=left, height=0.62, color=col[k], edgecolor="white", linewidth=1.2)
                if w >= 7:
                    a.text(left + w / 2, y, f"{w:.0f}", ha="center", va="center", color="white" if k != "equal" else ink, fontsize=7.5)
                left += w
            ties = {}  # runs that ended at the same value are stacked around the row, the others sit on it
            for x in c["final_runs"]:
                ties.setdefault(x, []).append(x)
            for x, same in ties.items():
                gap = min(0.13, 0.62 / len(same))  # many runs at one value stay inside their row
                b.scatter(same, [y + (i - (len(same) - 1) / 2) * gap for i in range(len(same))],
                          s=15, color=ink, alpha=0.8, linewidths=0, zorder=3)
            b.plot([c["final_median"]] * 2, [y - 0.36, y + 0.36], color="#B0B0B0", linewidth=2.4, zorder=2)
        a.set_yticks(ys); a.set_yticklabels([n for _, n in variants]); a.set_xlim(0, 100); a.set_ylim(-0.6, top)
        a.set_xticks([0, 25, 50, 75, 100]); a.tick_params(length=0); a.spines["left"].set_visible(False)
        runs = data["cells"][f"{label}|60|{variants[0][0]}"]["runs"]
        a.set_title(f"{label}, {runs} runs per {unit}", loc="left", fontsize=8.5, color=ink, pad=6)
        for x, text in ((BEST_FIT, "best fit"), (FIRST_FIT, "first fit")):
            b.axvline(x, color="#888888", linewidth=0.8, linestyle=(0, (3, 2)), zorder=1)
            if row == 0:
                b.text(x, 2.66, text, ha="center", va="bottom", fontsize=7, color="#555555", clip_on=False)
        b.set_yticks(ys); b.set_yticklabels([]); b.set_xlim(3.3, 4.85); b.set_ylim(-0.6, top); b.set_xticks([3.5, 3.75, 4.0, 4.25, 4.5, 4.75])
        b.tick_params(axis="y", length=0); b.spines["left"].set_visible(False); b.grid(axis="x", color=grid, linewidth=0.5)
        if row == len(groups) - 1:
            a.set_xlabel("proposals (%), against their parent heuristic")
            b.set_xlabel("final heuristic: bins above the lower bound (%)")
    handles = [plt.Rectangle((0, 0), 1, 1, color=col[k]) for k in ("better", "equal", "worse")]
    axes[0][0].legend(handles, ["better", "equal", "worse"], ncol=3, frameon=False, loc="lower left", bbox_to_anchor=(-0.02, 1.2),
                      handlelength=1, columnspacing=1.2, fontsize=7.5)
    axes[0][1].scatter([], [], s=15, color=ink, label="one run"); axes[0][1].plot([], [], color="#B0B0B0", linewidth=2.4, label="median")
    axes[0][1].legend(ncol=2, frameon=False, loc="lower left", bbox_to_anchor=(-0.02, 1.2), fontsize=7.5, handlelength=1.2)
    axes[0][1].text(3.32, 2.66, "better", ha="left", va="bottom", fontsize=7, color="#555555", clip_on=False)
    axes[0][1].annotate("", xy=(3.31, 2.5), xytext=(3.55, 2.5), arrowprops={"arrowstyle": "->", "color": "#888888", "lw": 0.8}, annotation_clip=False)
    fig.savefig(path, bbox_inches="tight")
    fig.savefig(path.replace(".pdf", ".png"), dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    data = build()
    json.dump(data, open(os.path.join(OUT, "case_study.json"), "w"), indent=1)
    open(os.path.join(OUT, "table_case_study.tex"), "w").write(table(data))
    figure(data, os.path.join(OUT, "fig_case_study.pdf"))
    anytime(data, os.path.join(OUT, "fig_anytime.pdf"))
    for k, c in data["cells"].items():
        print(f"{k:34} runs {c['runs']:2} final {c['final_median']:.2f} [{c['final_min']:.2f}, {c['final_max']:.2f}] held out {c['held_out_median']:.2f} "
              f"worse/equal/better {c['worse_pct']:.0f}/{c['equal_pct']:.0f}/{c['better_pct']:.0f} (worse per run {c['worse_runs'][0]}-{c['worse_runs'][-1]}) "
              f"loss {c['loss_median']} accepted {c['accepted_median']:g} calls {c['calls_per_run']:.0f} usd {c['usd_per_run']:.2f}")
    for k, t in data["tests"].items():
        print(k, t)
