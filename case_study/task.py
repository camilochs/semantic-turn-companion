"""The task of the case study: online bin packing, searched at the level of heuristics.

A candidate is a Python function priority(item, bins) -> one score per feasible bin, validated by the companion's
own parser (bpp_amortized.parse / feasible). Instances are generated here, larger than the demo's three toy lists,
so that first fit and best fit leave room below them: on the demo's instances best fit already reaches the lower
bound, which is why the earlier ablation could not tell two prompts apart.
"""
from __future__ import annotations
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

CAPACITY = 100
N_ITEMS = 1000
TRAIN_SEEDS = (1, 2, 3, 4, 5)
TEST_SEEDS = (101, 102, 103, 104, 105)


def instance(seed: int) -> list[int]:
    """Item sizes from a Weibull distribution (shape 3, scale 45), rounded and clipped to [1, CAPACITY]."""
    rng = random.Random(seed)
    return [min(CAPACITY, max(1, round(rng.weibullvariate(45.0, 3.0)))) for _ in range(N_ITEMS)]


def lower_bound(items: list[int]) -> int:
    return math.ceil(sum(items) / CAPACITY)


def pack_count(priority, items: list[int]) -> int:
    room: list[int] = []
    for item in items:
        feas = [i for i, free in enumerate(room) if free >= item]
        if feas:
            scores = priority(item, [room[i] for i in feas])
            j = feas[max(range(len(feas)), key=lambda k: scores[k])]
            room[j] -= item
        else:
            room.append(CAPACITY - item)
    return len(room)


def excess(priority, seeds) -> float:
    """Percent of bins above the lower bound, over the instances of `seeds` (lower is better)."""
    used = bound = 0
    for s in seeds:
        items = instance(s)
        used += pack_count(priority, items)
        bound += lower_bound(items)
    return 100.0 * (used - bound) / bound


FIRST_FIT = "def priority(item, bins):\n    return [-i for i in range(len(bins))]\n"
BEST_FIT = "def priority(item, bins):\n    return [-(b - item) for b in bins]\n"

_WORKER = r"""
import sys, json
sys.path.insert(0, {root!r}); sys.path.insert(0, {here!r})
from bpp_amortized import parse, feasible
from llm import envelope
import task
code = sys.stdin.read()
try:
    fn = parse(envelope(code)); feasible(fn)
    print(json.dumps({{"ok": True, "score": task.excess(fn, {seeds!r})}}))
except Exception as exc:
    print(json.dumps({{"ok": False, "error": (type(exc).__name__ + ": " + str(exc))[:300]}}))
"""


def evaluate(code: str, seeds=TRAIN_SEEDS, timeout: float = 30.0) -> dict:
    """Validate and score a candidate in a process of its own: generated code may loop for ever or raise anything."""
    worker = _WORKER.format(root=os.path.dirname(HERE), here=HERE, seeds=tuple(seeds))
    try:
        out = subprocess.run([sys.executable, "-c", worker], input=code, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"timeout: no result in {timeout:.0f} s"}
    line = out.stdout.strip().splitlines()[-1] if out.stdout.strip() else ""
    try:
        import json
        return json.loads(line)
    except Exception:
        return {"ok": False, "error": ("crash: " + (out.stderr.strip().splitlines() or ["no output"])[-1])[:300]}


if __name__ == "__main__":
    import time
    for name, code in (("first fit", FIRST_FIT), ("best fit", BEST_FIT)):
        t = time.time(); tr = evaluate(code, TRAIN_SEEDS); te = evaluate(code, TEST_SEEDS)
        print(f"{name:10} train excess {tr['score']:.2f}%  test excess {te['score']:.2f}%  ({time.time() - t:.1f} s for both)")
    print("invalid import ->", evaluate("import os\ndef priority(item, bins):\n    return [0 for b in bins]\n"))
    print("endless loop   ->", evaluate("def priority(item, bins):\n    while True:\n        pass\n", timeout=3))
    print("lower bounds (train):", [lower_bound(instance(s)) for s in TRAIN_SEEDS])
