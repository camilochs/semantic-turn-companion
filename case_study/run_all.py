"""Launches every run of one model, a few at a time.
Usage: python3 run_all.py <model> <out dir> <USD cap per run> [jobs] [seeds] [steps] [variants]"""
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
model, out = sys.argv[1:3]
cap = sys.argv[3]
jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 5
seeds = [int(s) for s in sys.argv[5].split(",")] if len(sys.argv) > 5 else [1, 2, 3, 4, 5]
steps = sys.argv[6] if len(sys.argv) > 6 else "20"
variants = sys.argv[7].split(",") if len(sys.argv) > 7 else ["C", "CS", "CSR"]  # to finish a subset of the runs
runs = [(v, s) for s in seeds for v in variants]


def preflight():
    """Before anything is paid for: one step of each variant from the state the runs spend their time in (the
    incumbent is best fit, the hard case; the first step, from first fit, is easy and hid this fault twice).
    An answer cut at the output limit, an answer without a candidate or a provider error stops the launch."""
    import time
    import run, task
    code = task.BEST_FIT.strip()
    score = task.evaluate(code)["score"]
    start = time.time()
    for v in ("C", "CS", "CSR"):
        reflection = ""
        calls = [("reflector", lambda: run.reflector_prompt(code, score, None))] if v == "CSR" else []
        calls.append(("generator", lambda: run.generator_prompt(v, code, score, [], reflection)))
        for kind, prompt in calls:
            r = run.call_model(model, prompt(), seed=0)
            where = f"pre-flight, variant {v}, {kind} call: {r['out']} output tokens, stop '{r['stop']}', {time.time() - start:.0f} s in"
            if r["stop"] in ("length", "max_tokens"):
                sys.exit(f"NOT LAUNCHED. The answer was cut at the output limit ({where}).")
            if kind == "reflector":
                reflection = r["text"]
            elif run.payload(r["text"]) is None:
                sys.exit(f"NOT LAUNCHED. The answer holds no candidate ({where}).")
            print("ok:", where, flush=True)


preflight()
def one(vs):
    v, s = vs
    r = subprocess.run([sys.executable, "run.py", "--model", model, "--variant", v, "--seed", str(s), "--out", out, "--cap", cap, "--steps", steps],
                       capture_output=True, text=True)
    return (r.stdout.strip().splitlines() or [r.stderr.strip()[-200:]])[-1]
with ThreadPoolExecutor(jobs) as pool:
    for line in pool.map(one, runs):
        print(line, flush=True)
print("ALL RUNS DONE", flush=True)
