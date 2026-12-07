# Case study: what does each content of the variation prompt buy? Registered before any run that counts (2026-12-07)

The Introduction of the tutorial asks what a variation prompt should carry besides the candidate: scores, code
or a reflection. This case study answers that question on one task, at the smallest cost that gives evidence.

## Question

At the level of a search over heuristics, with the candidate program always in the prompt: does adding scores, and
then a reflection, change how good a heuristic the search reaches, for the same number of evaluated candidates and
for the same number of model calls?

## Design, and the reason for each value

| value | choice | reason, recorded when chosen |
|---|---|---|
| problem | online bin packing, capacity 100, 1,000 items per instance, sizes Weibull(shape 3, scale 45) rounded and clipped to [1, 100] | the tutorial's own worked example is online bin packing; on its three toy instances best fit reaches the lower bound, so nothing could be told apart (the earlier ablation). Measured before any call: first fit 4.75% and best fit 4.41% of bins above the lower bound on the training instances, so there is room below both |
| instances | 5 to search on (seeds 1-5), 5 held out (seeds 101-105) | the search sees only the first five; the final heuristic is also scored on five it never saw |
| loop | Algorithm 1 of the tutorial: one incumbent, a candidate replaces it only if strictly better, one repair retry with the validator's message; start from first fit | the case study is the tutorial's own template, run |
| variants | C: candidate code. CS: candidate, its score and the outcomes of the last five attempts. CSR: CS plus a reflection of at most three sentences written by a second call that sees the incumbent and the last attempt | each adds one content and nothing else; the reflection costs one more call per step, which is counted |
| steps | 20 evaluated candidates per run | a budget, not a tuned value; the three-step smoke test already accepted a move |
| seeds | 5 runs per variant and model | the smallest number for which an exact permutation test can reach p = 1/252; a budget |
| models | fixed before their runs, all reported: see "Models" | no model is added or dropped after its results are seen |
| sampling | each provider's default sampling, the lowest standard reasoning setting where the provider has one, 8,000 output tokens allowed | several current models reject a temperature; the setting is reported per model |
| evaluation | each candidate validated and scored in a process of its own, 30 s limit | generated code can loop or raise anything |

## Measures

Primary: percent of bins above the lower bound on the training instances after 20 steps (equal evaluations).
Secondary: the same on the held-out instances; the same at equal calls (CSR after 10 steps against C and CS after
20); calls, tokens and cost per run; invalid and repaired proposals.

## What counts as a difference

Fixed before the runs: between two variants of one model, the medians differ by more than the larger of the two
interquartile ranges, and a one-sided exact permutation test on the 5 against 5 finals gives p <= 0.05. Anything
inside that is reported as no distinguishable difference, which is also an answer.

## Predictions (written before any run)

1. CS against C at equal evaluations: no distinguishable difference. With the code in the prompt, a number adds little.
2. CSR against CS at equal evaluations: CSR reaches a lower excess, distinguishably.
3. CSR against CS at equal calls: no distinguishable difference.

## Models

Pilot, to test the pipeline and measure spread and tokens, not reported as evidence: `openai/gpt-oss-120b` at
Together (0.15 / 0.60 USD per million tokens).

Models of the study, fixed by the first author on 2026-12-07 before any of them ran ("haz 1"), all reported:

| model | provider | USD per million tokens, in / out | setting |
|---|---|---|---|
| claude-sonnet-5-5 | Anthropic | 2.00 / 10.00 | effort low; default sampling (the model rejects a temperature) |
| gpt-6.2-sol | OpenAI | 2.00 / 10.00 | reasoning effort low; default sampling |
| DeepSeek-V4-Pro-0813 | Together | 1.32 / 3.96 | reasoning effort low (at its default it reasons about 50 s and 6,700 tokens per call, measured on one call) |

No fallback to another model inside a call: a refused call counts as an invalid proposal.

If a model stops for lack of credit (the first author's rule: "si alguno se queda sin crédito, redirige el diseño
para otra alternativa"): its finished runs are kept and reported as partial, and its missing runs are done on the
next substitute of this list, fixed now: `moonshotai/Kimi-K3.1-Pro` at Together (2.00 / 10.00), then
`zai-org/GLM-5.3` at Together (1.40 / 4.40). A substitute is named as such wherever its numbers appear.

## Scope the result can claim

One problem, one loop, twenty steps, the models named. It answers the question for this case and shows how to ask
it for another; it is not a ranking of prompt contents in general.

## Deviation, recorded when it happened (2026-12-07)

DeepSeek-V4-Pro-0813 was stopped before any of its runs finished, for a fault of the setup and not for lack of
credit: at the provider's lowest reasoning setting, 38 of its first 56 calls reasoned up to the 8,000-token limit
and were cut before writing an answer, which makes invalid proposals out of the limit and not out of the prompt.
Its logs are kept in `runs/deepseek-stopped/` and none of its outcomes enters the results. The third model is the
first substitute fixed above, `moonshotai/Kimi-K3.1-Pro` (one test call: 33 s, 1,370 output tokens, a valid
candidate). The second substitute, `zai-org/GLM-5.3`, showed the same fault on its one test call and is not used.

## Extension to 60 steps, registered before it ran (2026-12-07)

Ordered by the first author ("haz 1") after seeing the 20-step results of Claude Sonnet 5.5 and GPT-6.2 Sol, so
this extension is exploratory with respect to them and is reported as a second study, never merged with the first.

What was seen before registering it: after 20 steps the three variants ended between 4.26% and 4.41% in both
models (best fit is 4.41%), one of the registered comparisons passed the rule (GPT-6.2 Sol, CSR after 10 steps
against CS after 20, p = 0.044), and the medians of GPT-6.2 Sol were still falling between steps 8 and 11.

| value | choice | reason |
|---|---|---|
| steps | 60 evaluated candidates per run | three times the first budget: twenty steps reach best fit in one or two moves and leave little room to tell prompts apart; a budget, bounded by cost |
| models | claude-sonnet-5-5 and gpt-6.2-sol, same settings | the two models whose 20-step runs finished; the third model of the first study is left out for cost (about 19 USD at its price per call) |
| runs | 5 new runs per variant and model, run indices 11 to 15 | independent of the first study's runs |
| everything else | unchanged: problem, instances, loop, prompts, validation, the rule for a difference | |

Measures: excess after 60 steps (equal evaluations); CSR after 30 steps against C and CS after 60 (equal calls);
held-out instances; calls, tokens, cost, invalid and repaired proposals.

Predictions, written before any 60-step run:
1. CS against C at equal evaluations: no distinguishable difference in either model.
2. CSR against CS at equal evaluations: a difference in GPT-6.2 Sol, none in Claude Sonnet 5.5.
3. CSR after 30 steps against CS after 60: no distinguishable difference in either model.

Pause rule for the extension, ordered by the first author ("ve midiendo; si no es fuerte el resultado, pausa") and
written before any 60-step run finished: one look per model, when three runs of each variant have finished (run
indices 11 to 13). If the medians of the three variants then lie within 0.15 points of each other (the largest gap
between medians seen at 20 steps), the remaining runs of that model are stopped: more steps did not separate the
prompts, and the study is reported with three runs per variant and marked as stopped for futility. Otherwise the
five runs are completed. Stopping for lack of an effect cannot create one; no run is stopped for showing an effect.

Note on the first study, found on 2026-12-07 while its analysis was being checked: one run (GPT-6.2 Sol, CSR, run 3)
stopped at step 19 of 20 because it reached its spending limit of 0.15 USD; it is kept, with its 19 steps. The
comparison at equal calls reads every CSR run at step 10.

## Operator-level measure, registered for the extension before any 60-step result was read (2026-12-07)

The registered measures look at where the search ends. The tutorial is about the variation operator, and the logs
hold what it proposed at every step, so a second question can be asked of the same runs: how does a proposal
compare with the heuristic it was made from?

Per run, each step's proposal is put in one of four classes against the incumbent at that step: better (it
replaces the incumbent), equal (same excess), worse, or invalid after the repair. Reported per variant: the share
of each class, and the median loss of a worse proposal in points of excess.

Seen in the 20-step runs after their registered analysis, so exploratory there and reported as such (median of
five runs, share of worse proposals): GPT-6.2 Sol, C 90%, CS 70%, CSR 45%, with every C run above every CS run
and every CS run above every CSR run; Claude Sonnet 5.5, C 80%, CS 70%, CSR 75%, the runs overlapping.

Primary operator measure of the extension: the share of worse proposals per run, compared between variants of
one model with the rule already fixed (medians apart by more than the larger interquartile range, and the
one-sided exact permutation test at p <= 0.05; with three runs per variant that needs the two sets of runs not
to overlap at all).

Predictions, written before reading any 60-step run:
4. GPT-6.2 Sol: the share of worse proposals is lower with CS than with C, and lower with CSR than with CS.
5. Claude Sonnet 5.5: no distinguishable difference between the variants.

Look, Claude Sonnet 5.5 (2026-12-07, runs 11 to 13 of each variant finished): medians after 60 steps C 4.41%, CS
4.36%, CSR 4.31%, the largest gap 0.10 points, within 0.15: the remaining runs were stopped as the rule says. Two
runs of index 14 (C and CS) had already finished and are reported apart; the unfinished logs are kept in
`runs/ext60-stopped/` and enter nothing.

Second deviation on the third model (2026-12-07): `moonshotai/Kimi-K3.1-Pro` was stopped 17 minutes after it
started, before any run finished, for the same fault of the setup as DeepSeek: after the first step, 23 of its 32
calls reasoned up to the 8,000-token limit and were cut without an answer (11 of 16 steps invalid). Its logs are
kept in `runs/kimi-stopped/` and enter nothing. The list of substitutes is exhausted; the first study stands on
two models until the first author decides on a third.

Look, GPT-6.2 Sol (2026-12-07, runs 11 to 13 of each variant finished): medians after 60 steps C 3.96%, CS 3.76%,
CSR 4.36%, the largest gap 0.59 points, beyond 0.15: the five runs are completed, as the rule says.

Change to the pause rule, ordered by the first author after both looks ("haz lo que recomiendas", 2026-12-07): the
four runs of Claude Sonnet 5.5 that the rule stopped (C 15, CS 15, CSR 14, CSR 15) are run again from the start,
so that both models have five runs per variant. This reverses a registered stop after results of both models had
been seen; the three runs of the look are therefore also reported on their own, beside the five.

Third model, decided by the first author at the same time: none. The study stands on two models of two vendors.

From this point the launcher sends, before any batch, one step of each variant from best fit, and does not launch
if an answer is cut at the output limit or holds no candidate (it refused Kimi-K3.1-Pro at its first call).

Note on the extension (2026-12-07): one run (GPT-6.2 Sol, CSR, run 15) stopped at step 54 of 60 because it reached
its spending limit of 0.60 USD; it is kept with its 54 steps (its incumbent had not changed for about twenty steps).

## Second batch of the extension on GPT-6.2 Sol, registered before it ran (2026-12-07)

Ordered by the first author ("haz 2, antes de hacer 1") after the five 60-step runs per variant were read. What
they showed: final medians C 3.96%, CS 3.76%, CSR 4.26%, the runs overlapping (CS against CSR, one-sided exact
permutation test p = 0.17); the share of worse proposals C 97%, CS 57%, CSR 57%, with C apart from both (p = 0.004).

| value | choice | reason |
|---|---|---|
| runs | 5 more per variant, run indices 16 to 20, GPT-6.2 Sol, 60 steps | doubles the runs of the model where the final results came apart at the first look; a budget (about 4 USD) |
| spending limit per run | 0.90 USD | one run of the first batch was cut at 0.60 USD; no run should be cut |
| everything else | unchanged: problem, instances, loop, prompts, settings, validation | |

Analysis, fixed now. The question is the final excess after 60 steps. It is tested on the ten runs per variant
(11 to 20) with the rule already fixed, medians apart by more than the larger interquartile range and the
one-sided exact permutation test, but with the threshold halved to p <= 0.025, because the first five runs were
seen before the second five were ordered. The five new runs are also reported on their own. Nothing more is
added after this batch, whatever it shows.

Predictions, written before any run of the batch:
6. CS ends lower than CSR on the ten runs (a difference).
7. C against CS on the ten runs: no distinguishable difference.
8. The share of worse proposals in the five new runs: C above CS and above CSR, as in the first five.

Outcome of the second batch (2026-12-07; fifteen runs, none cut, none failed, 2.74 USD). Ten runs per variant,
GPT-6.2 Sol, 60 steps: final medians C 4.04%, CS 4.14%, CSR 4.26%; no comparison passes the rule at p <= 0.025
(CS against CSR p = 0.24, C against CS p = 0.49). Prediction 6 failed, prediction 7 held. Share of worse
proposals: C 97%, CS 62%, CSR 56%; every C run above every CS and every CSR run (exact p below 0.001); in the
five new runs alone C is above both (p = 0.004 each), so prediction 8 held. Nothing more is added.

## A search without a model at the same budget, registered before it ran (2026-12-07)

Authorised by the first author on 2026-12-07 ("te doy el sí"), after the readers of the revised text asked what
the same budget reaches with a hand-written operator. Nothing of it had run when this was written, except a
two-step smoke test (run index 999) that checked that the emitted functions pass the validator and that first fit
and best fit come out at 4.75% and 4.41%.

| value | choice | reason, recorded when chosen |
|---|---|---|
| loop | the one of the runs with a model: one incumbent from first fit, one proposal per step, strict improvement, the same validation and scoring, 60 evaluated candidates | only the variation operator may differ |
| representation | an expression tree for the priority of one bin: terminals item, free (remaining capacity), gap (free minus item), idx (position of the bin), the constants 1, 2, 5, 10, 50, 100; functions add, sub, mul, max, min, neg, abs; depth at most 5 | a small primitive set in the manner of genetic programming for bin packing; first fit is neg(idx) and best fit is neg(gap), so both references are inside the space; no division, to keep every tree valid |
| arm M | mutation of the incumbent: with probability 0.5 a random subtree is replaced by a random tree of depth at most 2, with 0.3 one node is changed for another of the same arity, with 0.2 the tree is wrapped in a new binary function with a random terminal | the three standard moves on a tree (subtree, point, grow); the probabilities are a choice, not tuned |
| arm R | random sampling: each proposal is a fresh random tree of depth at most 3, whatever the incumbent is | a control that shows what the representation gives without a search |
| runs | 10 per arm, run indices 21 to 30, random seeds fixed by the index | the number of runs of the model with ten |
| cost | none | no model is called |

Measures: the same as for the prompts: final excess on the search instances and on the held-out ones; each
proposal against the incumbent and against best fit. Comparison with the model's runs at 60 proposals by the
one-sided exact permutation test on the final excess; reported with the difference of medians and its bootstrap
interval. Whatever comes out is reported.

Predictions, written before any run:
9. Arm M reaches best fit (4.41%) in most runs and ends with a median final excess above the median of each GPT-6.2
   Sol prompt (4.04% to 4.26%).
10. Arm M ends at or below the medians of Claude Sonnet 5.5 (4.31% to 4.36%) in fewer than half of its runs.
11. Arm R ends above arm M.

Outcome of the search without a model (2026-12-07; twenty runs, no invalid proposal). Arm M: nine of ten runs
end at best fit (4.41%) and one at 4.21%; median 4.41%. Arm R: eight at best fit, 4.36% and 4.21%; median 4.41%.
Prediction 9 held (M reaches best fit in most runs; its median is above each GPT-6.2 Sol prompt, exact
permutation p <= 0.002). Prediction 10 held (one of ten runs at or below the Claude Sonnet 5.5 medians).
Prediction 11 failed: random sampling ends where mutation ends (p = 0.5).

## A generation hyper-heuristic with genetic programming, registered before it ran (2026-12-07)

Authorised by the first author ("sí, haz 1") after the readers from the lineage of genetic programming judged the
single-incumbent mutation at 60 evaluations too weak a reference for their field. Nothing of it had run when this
was written, except a 150-evaluation smoke test (run index 999) that checked the counting and the curve.

| value | choice | reason, recorded when chosen |
|---|---|---|
| search | tree GP: population 50, tournaments of 3, subtree crossover with probability 0.8, then one mutation of arm M with probability 0.2, one elite, depth at most 6 | standard settings at small scale; nothing was tuned, on purpose, since tuning would spend evaluations that are not counted |
| primitives | those of arm M | the same space of priority functions as the hand-written operator |
| start | first fit is one of the 50 initial individuals, the others are random trees of depth 1 to 4 | every other run starts from first fit |
| budget | 5,000 evaluated individuals per run, each scored individual counted, repeated trees included | a budget of the size this kind of search is normally given; about eighty times the 60 proposals of the runs with a model |
| runs | 10, run indices 31 to 40 | as the other arms without a model |
| validation and scoring | task.evaluate, as every other run | the same evaluator |

Measures: the best excess so far after each evaluation (the anytime curve); its value after 60 evaluations (the
budget of the runs with a model) and after 5,000; the held-out excess of the final heuristic; for each run, the
number of evaluations needed to reach best fit and to reach the median final excess of each prompt of each model
("not reached" when it never does). Whatever comes out is reported.

Predictions, written before any run:
12. After 60 evaluations the median best excess of the GP is not below best fit (4.41%).
13. After 5,000 evaluations its median is below the median final excess of every prompt of both models
    (the lowest is 4.04%).
14. The median number of evaluations the GP needs to reach 4.04% is above 60.

Outcome of the genetic programming reference (2026-12-07; ten runs of 5,000 evaluations, no invalid tree).
After 60 evaluations: median 4.41% (4.06% to 4.75%), at best fit: prediction 12 held. After 5,000: median 3.32%
(3.12% to 4.06%), below the median of every prompt of both models (exact permutation p <= 0.002 against each):
prediction 13 held. Held out: median 3.83% (best fit 4.74%). Evaluations to reach the median of a prompt: about
2,000 for GPT-6.2 Sol with the candidate alone (reached in eight of ten runs), 1,190 and 515 for its two other
prompts, 285 to 360 for those of Claude Sonnet 5.5: prediction 14 held.
