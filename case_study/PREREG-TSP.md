# Second example: a search over solutions (TSP). Written before any run that counts (2026-12-07)

The case study of `PREREG.md` is a search over heuristics. This second example runs the other level of the paper:
a search over solutions, in which the model returns the next solution itself and every run calls it. It is the
operator of the paper's first trace (a tour of the travelling salesman problem), run for real.

## Design, and the reason for each value

- **Task.** Euclidean TSP with 30 cities, coordinates drawn uniformly as integers from 0 to 100. Reason: the first
  trace of the paper is a TSP tour; 30 cities fit a prompt with room to spare and are enough for a nearest-neighbour
  tour to leave several per cent to gain.
- **Instances.** Five, seeds 201 to 205; one run per instance, prompt and model. Reason: a search over solutions is
  run per instance, so the instance is the unit of repetition; five is the smallest count of the first case study.
- **Loop.** Algorithm 1 as in `search.py`: one incumbent, strict improvement to accept, one repair of an invalid
  answer. It starts from the nearest-neighbour tour from city 0. Reason: the same loop as the first case study, and
  a start that a practitioner would use.
- **Budget.** 60 proposals per run. Reason: the budget of the first case study, so that the two can be read together.
- **Prompts.** `C`: the cities and the current tour. `CS`: the same plus the length of the current tour and the
  last five proposals with their lengths and outcomes. Reason: the candidate here is a solution encoding, so `C`
  carries no channel and `CS` adds the Numeric channel alone. No reflection: in the first case study it doubled the
  calls with no detectable gain, and this example is kept at the smallest cost that gives evidence.
- **Models.** GPT-6.2 Sol and Claude Sonnet 5.5, with the settings of the first case study. Reason: the same two.
- **Without a model, same budget.** A random 2-opt move (a random segment of the incumbent reversed) in the same
  loop, 60 evaluations, ten seeds per instance. Reason: the hand-written move every TSP practitioner has.
- **Without a model, usual budget.** 2-opt local search from the same start until no move improves, with the number
  of tours it evaluates. Reason: what the classical method reaches when it is given its own budget.
- **Reference.** For each instance, the best tour of 200 restarts of 2-opt from random tours. Lengths are reported
  as the percentage above that tour. Reason: a fixed yardstick per instance; an exact solver is not needed to rank.
- **Spending.** At most 0.50 USD per run and 6 USD in all. Before anything is launched, one step of each prompt is
  sent to each model and must return a valid tour.

- **Reading an answer.** A tour written with its first city again at the end (31 entries) is read as the closed
  tour of 30. Added before any run: in the check that precedes the launch one model answered in that form, and
  the launcher stopped without spending. Reason: it is the same tour, and refusing it would measure a format.

## What is reported

For each prompt and model: the final length (per instance and median), and every proposal against the tour it was
made from (shorter, equal, longer, invalid), as in the first case study. Beside them the two searches without a
model. With five instances the comparisons are paired and descriptive; the smallest one-sided p value an exact
paired test can give is 1/32, and it is reported as such.

## What is expected (written before the runs)

1. With the Numeric channel the share of proposals longer than their parent is lower than without it.
2. No expectation is stated for the final length of `C` against `CS`.
3. 2-opt with its own budget ends below both prompts.

## What happened (2026-12-07)

- The account of the first model ran out of credit between the check before the launch and the runs: its ten runs
  failed at their first call and spent nothing. The example is reported with one model, Claude Sonnet 5.5
  (ten runs, 1.78 USD), and the text says so.
- Expectation 1 held on every instance (proposals longer than their parent: 76% without the lengths, 24% with them;
  p = 1/32). No difference in the final length (medians 2.9% and 4.7% above the reference; the instances do not
  order the prompts). Expectation 3 held at the median: 2-opt with its own budget ends at 2.2%.
