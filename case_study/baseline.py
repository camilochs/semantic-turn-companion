"""A search without a model on the task of the case study, at the same budget and through the same evaluator.

The loop is the one of run.py: one incumbent that starts from first fit, one proposal per step, strict improvement
to accept, the same validation and scoring (task.evaluate) and the same number of evaluated candidates. Only the
variation operator differs. It is written by hand, in the tradition of genetic programming:

  M  mutation of the incumbent: a priority function is an expression tree over a small set of terminals and
     functions; a proposal replaces a random subtree, changes one node, or wraps the tree in a new function.
  R  random sampling: each proposal is a fresh random tree, whatever the incumbent is (a control for M).

A candidate is emitted as the same kind of Python function the models write, so it goes through the same
validator. Usage: python3 baseline.py --variant M --seed 21 --steps 60 --out runs/noLLM
"""
from __future__ import annotations
import argparse
import json
import os
import random

import task

TERMINALS = ["item", "free", "gap", "idx", "1", "2", "5", "10", "50", "100"]  # gap = free - item; idx = position of the bin
UNARY = ["neg", "abs"]
BINARY = ["add", "sub", "mul", "max", "min"]
MAX_DEPTH = 5


def random_tree(rng, depth):
    if depth == 0 or rng.random() < 0.3:
        return rng.choice(TERMINALS)
    if rng.random() < 0.25:
        return (rng.choice(UNARY), random_tree(rng, depth - 1))
    return (rng.choice(BINARY), random_tree(rng, depth - 1), random_tree(rng, depth - 1))


def depth(t):
    return 0 if isinstance(t, str) else 1 + max(depth(c) for c in t[1:])


def nodes(t, path=()):
    yield path
    if not isinstance(t, str):
        for i, c in enumerate(t[1:], start=1):
            yield from nodes(c, path + (i,))


def get(t, path):
    for i in path:
        t = t[i]
    return t


def put(t, path, new):
    if not path:
        return new
    parts = list(t)
    parts[path[0]] = put(t[path[0]], path[1:], new)
    return tuple(parts)


def mutate(rng, t):
    """One hand-written move on the incumbent: subtree replacement, a change of one node, or a new root."""
    for _ in range(50):
        u = rng.random()
        if u < 0.5:
            path = rng.choice(list(nodes(t)))
            new = put(t, path, random_tree(rng, 2))
        elif u < 0.8:
            path = rng.choice(list(nodes(t)))
            old = get(t, path)
            if isinstance(old, str):
                node = rng.choice([x for x in TERMINALS if x != old])
            elif len(old) == 2:
                node = (rng.choice([x for x in UNARY if x != old[0]]),) + old[1:]
            else:
                node = (rng.choice([x for x in BINARY if x != old[0]]),) + old[1:]
            new = put(t, path, node)
        else:
            new = (rng.choice(BINARY), t, rng.choice(TERMINALS))
        if new != t and depth(new) <= MAX_DEPTH:
            return new
    return t


def expr(t):
    if isinstance(t, str):
        return {"gap": "(free - item)"}.get(t, t)
    if t[0] == "neg":
        return f"(-{expr(t[1])})"
    if t[0] == "abs":
        return f"abs({expr(t[1])})"
    a, b = expr(t[1]), expr(t[2])
    return {"add": f"({a} + {b})", "sub": f"({a} - {b})", "mul": f"({a} * {b})",
            "max": f"max({a}, {b})", "min": f"min({a}, {b})"}[t[0]]


def code(t):
    return f"def priority(item, bins):\n    return [{expr(t)} for idx, free in enumerate(bins)]\n"


FIRST_FIT = ("neg", "idx")  # the same starting heuristic as the runs with a model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", choices=["M", "R"], required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=60)
    ap.add_argument("--out", default="runs/noLLM")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rng = random.Random(1000 * a.seed + (0 if a.variant == "M" else 1))
    stem = os.path.join(a.out, f"none_handwritten-{a.variant}-s{a.seed}")
    cur = FIRST_FIT
    score = task.evaluate(code(cur))["score"]
    curve, invalid, accepted = [], 0, 0
    with open(stem + ".jsonl", "w") as log:
        for step in range(1, a.steps + 1):
            cand = mutate(rng, cur) if a.variant == "M" else random_tree(rng, 3)
            res = task.evaluate(code(cand))
            entry = {"step": step, "kind": "outcome", "ok": bool(res.get("ok")), "error": res.get("error", ""),
                     "code": code(cand), "score": res.get("score"), "accepted": False, "repaired": False}
            if not entry["ok"]:
                invalid += 1
            elif entry["score"] < score - 1e-12:
                cur, score, entry["accepted"] = cand, entry["score"], True
                accepted += 1
            curve.append(score)
            log.write(json.dumps({**entry, "incumbent": score}) + "\n")
    summary = {"model": "none:handwritten", "variant": a.variant, "seed": a.seed, "steps": a.steps, "curve": curve,
               "final_train": score, "final_test": task.evaluate(code(cur), task.TEST_SEEDS)["score"], "final_code": code(cur),
               "calls": 0, "tokens_in": 0, "tokens_out": 0, "usd": 0.0,
               "invalid_steps": invalid, "repaired_steps": 0, "accepted_steps": accepted}
    json.dump(summary, open(stem + ".json", "w"), indent=1)
    print(f"{a.variant} seed {a.seed}: train {score:.2f}%  test {summary['final_test']:.2f}%  accepted {accepted}  invalid {invalid}")


if __name__ == "__main__":
    main()
