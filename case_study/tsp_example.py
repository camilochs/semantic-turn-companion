"""The second example of the case study: a search over solutions on the TSP (design and reasons: PREREG-TSP.md).

  python3 tsp_example.py preflight                      one step of each prompt and model; exits 1 if any fails
  python3 tsp_example.py run <out folder> [jobs]        the 20 runs with a model
  python3 tsp_example.py classical <out folder>         the two searches without a model and the reference tours
  python3 tsp_example.py report <out folder>            the numbers, and paper/tsp_example.json
"""
from __future__ import annotations
import concurrent.futures, glob, itertools, json, math, os, random, re, statistics, sys
import run as R

N, STEPS, SEEDS = 30, 60, (201, 202, 203, 204, 205)
MODELS = ("openai:gpt-6.2-sol", "anthropic:claude-sonnet-5-5")
VARIANTS = ("C", "CS")
CAP = 0.50


def instance(seed):
    rng = random.Random(seed)
    return [(rng.randint(0, 100), rng.randint(0, 100)) for _ in range(N)]


def length(cities, tour):
    return sum(math.dist(cities[tour[i]], cities[tour[(i + 1) % N]]) for i in range(N))


def nearest_neighbour(cities):
    tour, left = [0], set(range(1, N))
    while left:
        nxt = min(left, key=lambda j: math.dist(cities[tour[-1]], cities[j]))
        tour.append(nxt); left.remove(nxt)
    return tour


def two_opt(cities, tour):
    """First-improvement 2-opt to a local optimum. Returns the tour and the number of tours it evaluated."""
    best, evaluated, improved = length(cities, tour), 0, True
    while improved:
        improved = False
        for i, j in itertools.combinations(range(1, N), 2):
            cand = tour[:i] + tour[i:j + 1][::-1] + tour[j + 1:]
            evaluated += 1
            l = length(cities, cand)
            if l < best - 1e-9:
                tour, best, improved = cand, l, True
                break
    return tour, evaluated


def reference(cities, seed):
    rng = random.Random(1000 + seed)
    best = None
    for _ in range(200):
        t = list(range(N)); rng.shuffle(t)
        t, _ = two_opt(cities, t)
        if best is None or length(cities, t) < length(cities, best):
            best = t
    return best


def validate(text):
    m = re.search(r"<tour>(.*?)</tour>", text, re.S)
    if not m:
        return None, "no <tour>...</tour> block in the answer"
    try:
        tour = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
    except ValueError:
        return None, "the tour is not a list of integers"
    if len(tour) == N + 1 and tour[0] == tour[-1]:      # a closed tour written with its first city again at the end
        tour = tour[:-1]
    if sorted(tour) != list(range(N)):
        missing = sorted(set(range(N)) - set(tour)); twice = sorted({c for c in tour if tour.count(c) > 1})
        return None, f"not a permutation of 0..{N - 1}: missing {missing}, repeated {twice}, {len(tour)} entries"
    return tour, ""


def prompt(variant, cities, tour, cur, history):
    parts = ["Travelling salesman problem. Cities, as index: x y.\n" + "\n".join(f"{i}: {x} {y}" for i, (x, y) in enumerate(cities)),
             "Current tour (a closed tour; the last city returns to the first):\n" + str(tour)]
    if variant == "CS":
        rows = [f"- length {h['length']:.1f}: {h['outcome']}" if h["length"] else f"- invalid: {h['outcome']}" for h in history[-5:]]
        parts.append(f"Length of the current tour: {cur:.1f}.\nLast proposals:\n" + ("\n".join(rows) if rows else "- none yet"))
    parts.append(f"Propose a different tour that visits each of the {N} cities exactly once and is shorter than the current tour. "
                 f"Answer with the {N} indices in visiting order inside <tour> and </tour>, and nothing else.")
    return "\n\n".join(parts)


def one_run(model, variant, seed, out, steps=STEPS):
    cities = instance(seed); tour = nearest_neighbour(cities); cur = length(cities, tour)
    start, usd, history, log, cut = cur, 0.0, [], [], 0
    price = R.PRICES[model]
    for step in range(1, steps + 1):
        p = prompt(variant, cities, tour, cur, history)
        cand, why, repaired = None, "", False
        for attempt in range(2):                      # one repair, as in Algorithm 1
            a = R.call_model(model, p if attempt == 0 else p + f"\n\nYour previous answer was not valid ({why}). Answer again.", seed * 1000 + step * 10 + attempt)
            usd += (a["in"] * price[0] + a["out"] * price[1]) / 1e6
            cut = cut + 1 if a.get("stop") in ("length", "max_tokens") else 0
            if cut >= 3:
                raise RuntimeError("setup fault: three answers in a row were cut at the output limit")
            cand, why = validate(a["text"])
            if cand is not None:
                repaired = attempt == 1
                break
        if cand is None:
            entry = {"step": step, "length": None, "outcome": "invalid", "accepted": False}
        else:
            l = length(cities, cand)
            entry = {"step": step, "length": l, "repaired": repaired, "accepted": l < cur - 1e-9,
                     "outcome": "shorter, accepted" if l < cur - 1e-9 else ("equal, rejected" if abs(l - cur) <= 1e-9 else "longer, rejected")}
            entry["parent"] = cur
            if entry["accepted"]:
                tour, cur = cand, l
        entry["incumbent"] = cur
        history.append(entry); log.append(entry)
        if usd > CAP:
            break
    res = {"model": model, "variant": variant, "seed": seed, "start": start, "final": cur, "tour": tour, "usd": usd, "steps": len(log), "log": log}
    json.dump(res, open(os.path.join(out, f"{model.replace(':', '_').replace('/', '_')}-{variant}-s{seed}.json"), "w"))
    return res


def preflight():
    ok = True
    for model in MODELS:
        for variant in VARIANTS:
            cities = instance(SEEDS[0]); tour = nearest_neighbour(cities)
            a = R.call_model(model, prompt(variant, cities, tour, length(cities, tour), []), 1)
            cand, why = validate(a["text"])
            good = cand is not None and a.get("stop") not in ("length", "max_tokens")
            print(f"{model} {variant}: {'valid tour' if good else 'FAILED: ' + (why or 'answer cut at the output limit')} ({a['in']}+{a['out']} tokens)")
            ok = ok and good
    if not ok:
        print("NOT LAUNCHED: the hard step failed"); sys.exit(1)


def classical(out):
    res = {}
    for seed in SEEDS:
        cities = instance(seed); start = nearest_neighbour(cities); ref = reference(cities, seed)
        opt, evaluated = two_opt(cities, start)
        finals, classes = [], {"shorter": 0, "equal": 0, "longer": 0}
        for s in range(10):
            rng = random.Random(seed * 100 + s); tour, cur = start, length(cities, start)
            for _ in range(STEPS):
                i, j = sorted(rng.sample(range(1, N), 2))
                cand = tour[:i] + tour[i:j + 1][::-1] + tour[j + 1:]; l = length(cities, cand)
                classes["shorter" if l < cur - 1e-9 else ("equal" if abs(l - cur) <= 1e-9 else "longer")] += 1
                if l < cur - 1e-9:
                    tour, cur = cand, l
            finals.append(cur)
        res[seed] = {"reference": length(cities, ref), "start": length(cities, start), "two_opt": length(cities, opt), "two_opt_evaluations": evaluated,
                     "random_2opt_finals": finals, "random_2opt_classes": classes}
    json.dump(res, open(os.path.join(out, "classical.json"), "w"), indent=1)
    for seed, r in res.items():
        print(seed, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items() if k != "random_2opt_finals"}, "random 2-opt median", round(statistics.median(r["random_2opt_finals"]), 1))


def report(out):
    cl = {int(k): v for k, v in json.load(open(os.path.join(out, "classical.json"))).items()}
    ex = lambda seed, l: 100 * (l / cl[seed]["reference"] - 1)
    data = {"n": N, "steps": STEPS, "seeds": list(SEEDS), "cells": {}, "classical": {}}
    med = statistics.median
    data["classical"] = {"start": med(ex(s, cl[s]["start"]) for s in SEEDS), "random_2opt_60": med(ex(s, med(cl[s]["random_2opt_finals"])) for s in SEEDS),
                         "two_opt": med(ex(s, cl[s]["two_opt"]) for s in SEEDS), "two_opt_evaluations": med(cl[s]["two_opt_evaluations"] for s in SEEDS),
                         "start_by_seed": [ex(s, cl[s]["start"]) for s in SEEDS], "two_opt_by_seed": [ex(s, cl[s]["two_opt"]) for s in SEEDS],
                         "random_2opt_by_seed": [ex(s, med(cl[s]["random_2opt_finals"])) for s in SEEDS]}
    tot = sum(sum(cl[s]["random_2opt_classes"].values()) for s in SEEDS)
    data["classical"]["random_2opt_longer_pct"] = 100 * sum(cl[s]["random_2opt_classes"]["longer"] for s in SEEDS) / tot
    for model in MODELS:
        for v in VARIANTS:
            runs = sorted((json.load(open(p)) for p in glob.glob(os.path.join(out, f"{model.replace(':', '_')}-{v}-s*.json"))), key=lambda r: r["seed"])
            if not runs:
                continue
            props = [e for r in runs for e in r["log"]]
            share = lambda r, kind: 100 * sum(1 for e in r["log"] if (e["length"] is None) == (kind == "invalid") and (kind == "invalid" or e["outcome"].startswith(kind))) / len(r["log"])
            data["cells"][f"{model}|{v}"] = {"runs": len(runs), "final_by_seed": [ex(r["seed"], r["final"]) for r in runs], "final_median": med(ex(r["seed"], r["final"]) for r in runs),
                "longer_pct": 100 * sum(1 for e in props if e["length"] is not None and e["outcome"].startswith("longer")) / len(props),
                "shorter_pct": 100 * sum(1 for e in props if e["length"] is not None and e["outcome"].startswith("shorter")) / len(props),
                "equal_pct": 100 * sum(1 for e in props if e["length"] is not None and e["outcome"].startswith("equal")) / len(props),
                "invalid_pct": 100 * sum(1 for e in props if e["length"] is None) / len(props),
                "longer_by_seed": [share(r, "longer") for r in runs], "usd_per_run": med(r["usd"] for r in runs), "usd_total": sum(r["usd"] for r in runs),
                "steps": [r["steps"] for r in runs], "accepted_median": med(sum(1 for e in r["log"] if e["accepted"]) for r in runs)}
    for model in MODELS:
        a, b = data["cells"].get(f"{model}|C"), data["cells"].get(f"{model}|CS")
        if a and b and a["runs"] == b["runs"] == len(SEEDS):
            d = [x - y for x, y in zip(a["longer_by_seed"], b["longer_by_seed"])]   # paired by instance; exact sign-flip test, one-sided
            stat = sum(d); n = sum(1 for signs in itertools.product((1, -1), repeat=len(d)) if sum(s * x for s, x in zip(signs, d)) >= stat - 1e-12)
            data["cells"][f"{model}|CS"]["p_fewer_longer_than_C"] = n / 2 ** len(d)
            f = [x - y for x, y in zip(a["final_by_seed"], b["final_by_seed"])]
            data["cells"][f"{model}|CS"]["final_gap_C_minus_CS_by_seed"] = f
    os.makedirs(os.path.join(R.HERE if hasattr(R, "HERE") else os.path.dirname(os.path.abspath(__file__)), "paper"), exist_ok=True)
    json.dump(data, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper", "tsp_example.json"), "w"), indent=1)
    c = data["classical"]
    print(f"start (nearest neighbour): {c['start']:.1f}% above the reference   random 2-opt move, 60 evaluations: {c['random_2opt_60']:.1f}% ({c['random_2opt_longer_pct']:.0f}% of its moves longer)   2-opt to a local optimum: {c['two_opt']:.1f}% after {c['two_opt_evaluations']:.0f} evaluations")
    for k, x in data["cells"].items():
        print(f"{k:32s} runs {x['runs']}  final {x['final_median']:.1f}% {[round(v, 1) for v in x['final_by_seed']]}  proposals longer/equal/shorter/invalid {x['longer_pct']:.0f}/{x['equal_pct']:.0f}/{x['shorter_pct']:.0f}/{x['invalid_pct']:.0f}  accepted {x['accepted_median']:.0f}  USD per run {x['usd_per_run']:.2f}" + (f"  p(fewer longer than C) = {x['p_fewer_longer_than_C']:.3f}" if "p_fewer_longer_than_C" in x else ""))
    print("total USD:", round(sum(x["usd_total"] for x in data["cells"].values()), 2))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "preflight":
        preflight()
    elif cmd == "classical":
        os.makedirs(sys.argv[2], exist_ok=True); classical(sys.argv[2])
    elif cmd == "report":
        report(sys.argv[2])
    elif cmd == "run":
        out = sys.argv[2]; os.makedirs(out, exist_ok=True); jobs = int(sys.argv[3]) if len(sys.argv) > 3 else 5
        preflight()
        todo = [(m, v, s) for m in MODELS for v in VARIANTS for s in SEEDS if not os.path.exists(os.path.join(out, f"{m.replace(':', '_')}-{v}-s{s}.json"))]
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            futs = {pool.submit(one_run, m, v, s, out): (m, v, s) for m, v, s in todo}
            for f in concurrent.futures.as_completed(futs):
                m, v, s = futs[f]
                try:
                    r = f.result(); print(f"done {m} {v} s{s}: {r['start']:.1f} -> {r['final']:.1f} in {r['steps']} steps, {r['usd']:.2f} USD", flush=True)
                except Exception as e:
                    print(f"FAILED {m} {v} s{s}: {e}", flush=True)
