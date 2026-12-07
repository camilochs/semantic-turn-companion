"""Algorithm 1 of the paper: an LLM variation operator with bounded repair.

This is the reference build loop.  It keeps the incumbent the search walks (`cur`)
separate from the best candidate ever evaluated (`best`): `best` is updated for every
evaluated candidate, before and independently of acceptance, so it stays correct under
any acceptance rule, including rules that reject an improving candidate or accept a
worsening one.  Parsing, the feasibility check and the evaluation all run inside one
handler, because a generated program can raise anything; whatever is raised counts as a
failed attempt and its message goes into the repair prompt.

A problem is plugged in through `spec`, which must supply four methods:
    render(cur, score, feedback) -> str        # assemble the prompt (Section 4.2)
    parse(text) -> artifact                    # schema + syntax (Algorithm 2)
    feasible(artifact) -> True | raises ValueError   # domain feasibility
    repair_prompt(prompt, text, err) -> str    # append the diagnostic, re-prompt
"""
from __future__ import annotations
from typing import Any, Callable, List, Tuple


def build_and_validate(llm, evaluator: Callable[[Any], float],
                       accept: Callable[[Any, float, Any, float], bool],
                       incumbent: Any, spec, budget: int, retries: int,
                       minimize: bool = True) -> Tuple[Any, float, List[tuple]]:
    cur = best = incumbent
    cur_score = best_score = evaluator(incumbent)
    feedback: List[tuple] = []
    log: List[tuple] = []
    for t in range(budget):
        prompt = spec.render(cur, cur_score, feedback)
        ok, cand, score_c, err = False, None, None, None
        for _ in range(retries + 1):
            text = llm.sample(prompt)
            try:
                cand = spec.parse(text)        # envelope and payload
                spec.feasible(cand)            # constraints
                score_c = evaluator(cand)      # may run generated code
                ok = True
                break
            except Exception as exc:           # whatever was raised
                err = f"{type(exc).__name__}: {exc}"
                prompt = spec.repair_prompt(prompt, text, err)
        if not ok:
            feedback.append(("invalid", err))
            log.append((t, "invalid", err))
            continue
        better = score_c < best_score if minimize else score_c > best_score
        if better:                             # every evaluated candidate
            best, best_score = cand, score_c
        if accept(cand, score_c, cur, cur_score):
            cur, cur_score = cand, score_c
            feedback.append(("accepted", score_c))
            log.append((t, "accepted", score_c))
        else:
            feedback.append(("rejected", score_c))
            log.append((t, "rejected", score_c))
    return best, best_score, log
