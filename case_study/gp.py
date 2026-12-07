"""A generation hyper-heuristic with genetic programming on the task of the case study: the classical way of
searching the space of priority functions, given a population and a budget of its usual size.

It uses the primitive set of baseline.py and the same validator and evaluator as every other run (task.evaluate).
Standard tree GP at small scale, with nothing tuned: a population of 50, tournaments of 3, subtree crossover with
probability 0.8, then one of the hand-written mutations of baseline.py with probability 0.2, one elite, depth at
most 6. First fit, the starting heuristic of every other run, is one of the initial individuals.
Every individual that is scored counts as one evaluation, whether or not the same tree was scored before.

Usage: python3 gp.py --seed 31 --evaluations 5000 --out runs/gp
"""
from __future__ import annotations
import argparse
import json
import os
import random

import task
from baseline import FIRST_FIT, code, depth, get, mutate, nodes, put, random_tree

POP, TOURNAMENT, P_CROSS, P_MUT, MAX_DEPTH = 50, 3, 0.8, 0.2, 6


def crossover(rng, a, b):
    for _ in range(10):
        child = put(a, rng.choice(list(nodes(a))), get(b, rng.choice(list(nodes(b)))))
        if depth(child) <= MAX_DEPTH:
            return child
    return a


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--evaluations", type=int, default=5000)
    ap.add_argument("--out", default="runs/gp")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = random.Random(1000 * a.seed + 7)
    seen: dict = {}
    curve: list = []       # best excess so far after each evaluation
    best = {"tree": None, "score": float("inf")}

    def score(tree):
        if tree not in seen:
            res = task.evaluate(code(tree))
            seen[tree] = res["score"] if res.get("ok") else float("inf")
        if seen[tree] < best["score"]:
            best["tree"], best["score"] = tree, seen[tree]
        curve.append(best["score"])
        return seen[tree]

    def pick(pop):
        return min(rng.sample(pop, TOURNAMENT), key=lambda p: p[1])[0]

    trees = [FIRST_FIT] + [random_tree(rng, rng.randint(1, 4)) for _ in range(POP - 1)]
    pop = [(t, score(t)) for t in trees]
    while len(curve) < a.evaluations:
        elite = min(pop, key=lambda p: p[1])
        new = [elite]
        while len(new) < POP and len(curve) < a.evaluations:
            child = crossover(rng, pick(pop), pick(pop)) if rng.random() < P_CROSS else pick(pop)
            if rng.random() < P_MUT:
                child = mutate(rng, child)
            if depth(child) > MAX_DEPTH:
                continue
            new.append((child, score(child)))
        pop = new
    summary = {"model": "none:gp", "variant": "GP", "seed": a.seed, "evaluations": len(curve), "curve": curve,
               "final_train": best["score"], "final_test": task.evaluate(code(best["tree"]), task.TEST_SEEDS)["score"],
               "final_code": code(best["tree"]), "distinct_trees": len(seen),
               "invalid": sum(1 for v in seen.values() if v == float("inf")), "calls": 0, "usd": 0.0}
    json.dump(summary, open(os.path.join(a.out, f"none_gp-GP-s{a.seed}.json"), "w"))
    at = lambda n: curve[min(n, len(curve)) - 1]
    print(f"GP seed {a.seed}: after 60 evaluations {at(60):.2f}%  after 500 {at(500):.2f}%  after {len(curve)} {best['score']:.2f}%  "
          f"held out {summary['final_test']:.2f}%  distinct trees {len(seen)}")


if __name__ == "__main__":
    main()
