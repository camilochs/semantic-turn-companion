"""One run of the case study: a search over heuristics for online bin packing in which the variation step is a
model call, with one of three prompts that differ only in what they contain.

  C    the candidate (the current heuristic's code)
  CS   the candidate and scores (its score and the outcomes of earlier attempts)
  CSR  the candidate, scores and a reflection: text about the search, written by a second model call per step

The loop is Algorithm 1 of the tutorial: one incumbent, strict improvement to accept, one repair retry with the
validator's message. Every call is logged with its tokens. Usage:

  python3 run.py --model together:openai/gpt-oss-120b --variant CS --seed 1 --steps 20 --out runs/pilot
"""
from __future__ import annotations
import argparse
import json
import os
import re
import time
import urllib.error
import urllib.request

import task

DESCRIPTION = (
    "Online bin packing: items arrive one at a time; each item goes into the open bin with the highest priority "
    "among those it fits in, or into a new bin when it fits in none. Bin capacity is 100.\n"
    "A heuristic is a Python function priority(item, bins): `item` is the size of the arriving item, `bins` is "
    "the list of remaining capacities of the open bins the item fits in; it returns a list with one score per "
    "bin (the highest score wins)."
)
CONTRACT = (
    "No imports. Only these names are available: abs, min, max, len, sum, range, sorted, enumerate, float, int, "
    "list.\nAnswer with exactly this envelope and nothing else:\nCANDIDATE\nid: h\nrepresentation: python\n"
    "payload:\n<the complete function>\nEND_CANDIDATE"
)

# USD per million tokens (input, output), read from each provider's price list on 2026-12-07.
PRICES = {
    "together:openai/gpt-oss-120b": (0.15, 0.60),
    "together:deepseek-ai/DeepSeek-V4-Pro-0813": (1.32, 3.96),
    "openai:gpt-6.2-sol": (2.00, 10.00),
    "anthropic:claude-sonnet-5-5": (2.00, 10.00),
    "anthropic:claude-opus-5-5": (4.00, 20.00),
    "together:moonshotai/Kimi-K3.1-Pro": (2.00, 10.00),  # substitutes, in this order, if a model runs out of credit
    "together:zai-org/GLM-5.3": (1.40, 4.40),
}


def call_model(model: str, prompt: str, seed: int) -> dict:
    """One model call. Returns the text and the tokens billed."""
    provider, name = model.split(":", 1)
    if provider == "anthropic":
        import anthropic  # the vendor's SDK
        client = anthropic.Anthropic()
        msg = client.messages.create(model=name, max_tokens=8000, output_config={"effort": "low"},
                                     messages=[{"role": "user", "content": prompt}])
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        return {"text": text, "in": msg.usage.input_tokens, "out": msg.usage.output_tokens, "stop": msg.stop_reason}
    url, key = {"together": ("https://api.together.xyz/v1/chat/completions", "TOGETHER_API_KEY"),
                "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY")}[provider]
    body = {"model": name, "messages": [{"role": "user", "content": prompt}], "seed": seed}
    if provider == "openai":
        body.update(reasoning_effort="low", max_completion_tokens=8000)
    elif "DeepSeek-V4-Pro" in name:
        body.update(reasoning_effort="low", max_tokens=8000)  # it reasons for a minute per call otherwise
    else:
        body.update(temperature=1.0, max_tokens=8000)
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Authorization": "Bearer " + os.environ[key], "Content-Type": "application/json", "User-Agent": "case-study/1.0"})
    for attempt in range(5):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=180))
            break
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:300]
            # no credit, no access or a malformed request will not get better by asking again
            if exc.code in (400, 401, 402, 403, 404) or "insufficient_quota" in detail or "credit" in detail.lower():
                raise RuntimeError(f"HTTP {exc.code}: {detail}")
            if attempt == 4:
                raise RuntimeError(f"HTTP {exc.code} after five tries: {detail}")
            time.sleep(5 * (attempt + 1))
        except Exception:  # the network: wait and ask again
            if attempt == 4:
                raise
            time.sleep(5 * (attempt + 1))
    u = r.get("usage", {})
    return {"text": r["choices"][0]["message"].get("content") or "", "in": u.get("prompt_tokens", 0),
            "out": u.get("completion_tokens", 0), "stop": r["choices"][0].get("finish_reason")}


def payload(text: str) -> str | None:
    m = re.search(r"CANDIDATE(.*?)END_CANDIDATE", text, re.S)
    if not m:
        return None
    p = re.search(r"payload:\s*(.*)", m.group(1), re.S)
    code = p.group(1).strip() if p else ""
    code = re.sub(r"^```(?:python)?\s*|\s*```$", "", code).strip()  # a fenced payload is still the payload
    return code or None


def history_lines(history: list[dict]) -> str:
    rows = [f"- attempt {h['step']}: " + (f"{h['score']:.2f}% ({'accepted' if h['accepted'] else 'rejected'})"
                                          if h["ok"] else f"invalid ({h['error']})") for h in history[-5:]]
    return "\n".join(rows) if rows else "- none yet"


def generator_prompt(variant: str, code: str, score: float, history: list[dict], reflection: str) -> str:
    parts = [DESCRIPTION, "Current heuristic:\n" + code]
    if variant in ("CS", "CSR"):
        parts.append(f"Its score: {score:.2f}% of bins above the lower bound on the training instances (lower is "
                     f"better).\nEarlier attempts in this run:\n{history_lines(history)}")
    if variant == "CSR":
        parts.append("Reflection on the search so far:\n" + reflection)
    parts.append("Write a different heuristic that uses fewer bins.\n" + CONTRACT)
    return "\n\n".join(parts)


def reflector_prompt(code: str, score: float, last: dict | None) -> str:
    if last is None:
        attempt = "Last attempt: none yet."
    elif last["ok"]:
        attempt = (f"Last attempt (score {last['score']:.2f}%, {'accepted' if last['accepted'] else 'rejected'}):\n"
                   f"{last['code']}")
    else:
        attempt = f"Last attempt (invalid: {last['error']}):\n{last.get('code') or '(no code could be read)'}"
    return "\n\n".join([DESCRIPTION, f"Current heuristic (score {score:.2f}% of bins above the lower bound, lower is "
                        f"better):\n{code}", attempt,
                        "In at most three sentences, say what in these programs explains their scores and which "
                        "change is most likely to use fewer bins. Do not write code."])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--variant", required=True, choices=["C", "CS", "CSR"])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cap", type=float, default=1.0, help="USD this run may spend before it stops")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.join(a.out, f"{a.model.replace('/', '_').replace(':', '_')}-{a.variant}-s{a.seed}")
    if os.path.exists(stem + ".json"):
        print("already done:", stem)
        return
    price_in, price_out = PRICES[a.model]
    log = open(stem + ".jsonl", "w")
    spend = {"calls": 0, "in": 0, "out": 0}

    def ask(kind: str, step: int, prompt: str) -> str:
        r = call_model(a.model, prompt, seed=1000 * a.seed + spend["calls"])
        spend["calls"] += 1; spend["in"] += r["in"]; spend["out"] += r["out"]
        log.write(json.dumps({"step": step, "kind": kind, "prompt": prompt, "text": r["text"], "in": r["in"],
                              "out": r["out"], "stop": r["stop"]}) + "\n"); log.flush()
        # An answer cut at the output limit is a fault of the setup, not a bad proposal. Two models spent
        # 3.46 USD this way before anyone looked (2026-12-07), so three in a row end the run, loudly.
        spend["cut"] = spend.get("cut", 0) + 1 if r["stop"] in ("length", "max_tokens") else 0
        if spend["cut"] >= 3:
            raise RuntimeError("setup fault: three calls in a row were cut at the output limit")
        return r["text"]

    cost = lambda: (spend["in"] * price_in + spend["out"] * price_out) / 1e6
    code = task.FIRST_FIT.strip()
    score = task.evaluate(code)["score"]
    history: list[dict] = []
    curve = []
    for step in range(1, a.steps + 1):
      try:
          if cost() > a.cap:
              print(f"stopped at step {step}: the run reached its cap of {a.cap} USD")
              break
          reflection = ask("reflector", step, reflector_prompt(code, score, history[-1] if history else None)) \
              if a.variant == "CSR" else ""
          prompt = generator_prompt(a.variant, code, score, history, reflection)
          entry = {"step": step, "ok": False, "error": "", "code": None, "score": None, "accepted": False, "repaired": False}
          for attempt in range(2):  # the proposal and one repair
              text = ask("generator" if attempt == 0 else "repair", step, prompt)
              cand = payload(text)
              result = task.evaluate(cand) if cand else {"ok": False, "error": "schema error: no CANDIDATE envelope with a payload"}
              entry.update(code=cand, repaired=attempt == 1)
              if result["ok"]:
                  entry.update(ok=True, score=result["score"], error="")
                  break
              entry["error"] = result["error"]
              prompt = prompt + f"\n\nYour previous answer failed validation: {result['error']}. Answer again with a valid envelope."
          if entry["ok"] and entry["score"] < score:
              entry["accepted"] = True
              code, score = entry["code"], entry["score"]
          history.append(entry)
          curve.append(score)
          log.write(json.dumps({"step": step, "kind": "outcome", **entry, "incumbent": score}) + "\n"); log.flush()
      except Exception as exc:  # the provider refused the call for good (no credit, no access): keep what was done
        json.dump({"model": a.model, "variant": a.variant, "seed": a.seed, "failed_at_step": step, "error": str(exc)[:400],
                   "curve": curve, "calls": spend["calls"], "usd": round(cost(), 4)}, open(stem + ".failed.json", "w"), indent=1)
        print(f"{a.variant} seed {a.seed}: FAILED at step {step}: {str(exc)[:160]}")
        raise SystemExit(2)
    summary = {"model": a.model, "variant": a.variant, "seed": a.seed, "steps": len(curve), "curve": curve,
               "final_train": score, "final_test": task.evaluate(code, task.TEST_SEEDS)["score"], "final_code": code,
               "calls": spend["calls"], "tokens_in": spend["in"], "tokens_out": spend["out"], "usd": round(cost(), 4),
               "invalid_steps": sum(1 for h in history if not h["ok"]), "repaired_steps": sum(1 for h in history if h["ok"] and h["repaired"]),
               "accepted_steps": sum(1 for h in history if h["accepted"])}
    json.dump(summary, open(stem + ".json", "w"), indent=1)
    print(f"{a.variant} seed {a.seed}: train {summary['final_train']:.2f}%  test {summary['final_test']:.2f}%  "
          f"calls {summary['calls']}  tokens {spend['in']}+{spend['out']}  ${summary['usd']}  invalid {summary['invalid_steps']}")


if __name__ == "__main__":
    main()
