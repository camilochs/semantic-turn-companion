# Companion code — *From Hand-Crafted to LLM-Based Variation Operators in Metaheuristics*

An LLM variation operator is easy to describe and fiddly to build. The model returns
text. Something has to find the answer inside that text, decide whether it is a
solution at all, and say what was wrong when it is not. That part is most of the
code, and it is the part a paper has no room for. So it is here, running.

Everything runs offline. A mock model returns completions from a fixed pool, so the
loop goes all the way through and lands on the same numbers every time, on any
machine, with no API key. There is an optional Claude adapter for real runs.

```bash
uv run reproduce.py --with-notebooks --jit
```

```
13 passed, 0 skipped, 0 failed
```

The code is Python 3.9 and the standard library, so `python3 reproduce.py` works
too. The examples use `uv` because it picks the interpreter for you and because the
notebooks need Jupyter, which that command pulls in for the run and leaves nothing
behind. To check the oldest version the code claims to support, `uv run --python 3.9
reproduce.py`.

## Start with the notebooks

Six of them, in order. They carry their output, so GitHub shows the traces and the
figures without you running a thing.

1. [**An operator, taken apart**](notebooks/01_anatomy.ipynb). One step done by hand,
   cell by cell, before the loop does it for you. Ends with the reason the loop keeps
   two solutions instead of one.
2. [**Refusing a reply, and saying why**](notebooks/02_validate_and_repair.ipynb). The
   three layers of the validator, and what one retry buys when the message is specific.
3. [**The model proposes the solution**](notebooks/03_tsp_transient.ipynb). The traced
   iteration of the tutorial, with the tours drawn and the model calls counted.
4. [**The model writes the heuristic**](notebooks/04_bpp_amortized.ipynb). The same loop
   through program space, the packings drawn side by side, and the instance that costs
   no model call at all.
5. [**What is the operator conditioned on?**](notebooks/05_the_lens.ipynb). The three
   channels on one task, the rule that decides which one is load-bearing, and both maps.
6. [**Putting the rule to the test**](notebooks/06_drop_channel_ablation.ipynb). The
   ablation, a negative result, and the measurement that shows why this task could not
   have answered the question.

The figures are drawn in SVG from the standard library, so the notebooks add Jupyter
and nothing else.

## The demos

```bash
uv run tsp_transient.py
```

```
incumbent [0, 2, 3, 4, 1]  length 9.236
  step 0: accepted 8.0
  step 1: rejected 9.236
  step 2: rejected 10.893
best [0, 1, 2, 3, 4]  length 8.000
```

This is the traced iteration of the tutorial. The first completion the model returns
is `[0, 1, 4, 4, 2]`, which is not a tour: city 4 twice, city 3 missing. The validator
says so in those words, the words go back to the model, and the second attempt comes
back as `[0, 1, 2, 3, 4]`. The repair happens inside step 0, which is why the log
shows three steps and not four.

```bash
uv run bpp_amortized.py
```

```
lower bound (total bins) = 19
first-fit start: total bins = 22  (gap 15.8%)
  step 0: rejected 22
  step 1: accepted 19
  step 2: rejected 22
  step 3: rejected 19
best heuristic: total bins = 19  (gap 0.0%)
```

Same loop, different artifact. Here the model writes a `priority(item, bins)`
function and the search walks through programs. It starts from first fit at 22 bins
and finds best fit at 19, which is the lower bound. The model is paid once; the
heuristic it wrote then runs on new instances for free.

## The same loop in C++

Most metaheuristic code is written in C++, so the loop is there too, header-only,
C++17, nothing to install.

```bash
make -C cpp && ./cpp/bin/tsp_transient
```

That prints the five lines above, byte for byte. Both implementations are compared
against the same file, `expected/tsp_transient.txt`, which turns the port into the
strongest check in the repository: if the two ever disagree, Algorithm 1 as written
in the paper leaves something open, and `reproduce.py` is where it surfaces. I
checked it under `g++` and `clang++`.

There is a second one worth your time:

```bash
make -C cpp jit && ./cpp/bin/bpp_ahd_jit
```

The operator emits C++ and the loop compiles it. The middle layer of the validator
stops being a parser and becomes the compiler, and what the repair prompt hands back
is a compiler diagnostic. It reaches the same trace as the Python demo, 22 bins down
to 19. Whether the artifact is Python source or C++ source turns out to be a design
choice, and here is the evidence.

Do not point a live model at that demo outside a container. Compiling and running
whatever a model wrote is exactly as dangerous as it sounds. The candidate runs in
its own process, which is the only isolation on offer.

## What is in here

| File | Maps to | What it is |
|---|---|---|
| `search.py` | Algorithm 1 | the build loop with bounded repair. It keeps the incumbent the search walks apart from the best artifact seen, so it stays correct under an acceptance rule that may take a worsening move |
| `llm.py` | §*Developing LLM variation operators* | the model interface: offline `MockLLM`, optional `AnthropicLLM`, and the loader for the completion pools |
| `tsp_transient.py` | §*One traced iteration* | the transient, numeric-conditioned operator |
| `bpp_amortized.py` | §*A second trace: a code-emitting operator* | the amortized, code-conditioned operator |
| `case_study/` | §*A case study* | the runs behind the paper's case study: three prompts, two models, the same search without a model, and genetic programming, all on one task. Start at [`case_study/PREREG.md`](case_study/PREREG.md) |
| `ablation.py`, `candidates.json` | | an earlier, smaller check on the bin-packing demo: the same prompt with and without the natural-language idea |
| `fixtures/` | | the completions the mock model returns. One file, read by Python and by C++, because two copies of a pool drift on the first edit |
| `cpp/` | Algorithm 1, again | the port and the emitted-C++ demo. See [`cpp/README.md`](cpp/README.md) |
| `expected/` | | the frozen output of each demo |
| `tests/` | Algorithms 1 and 2 | invariants the demos never reach: non-monotone acceptance, exhausted retries, each way the validator can refuse |
| `reproduce.py` | | runs all of it and says what matched |

Each artifact is mapped to the paper by section title, not by number. The numbering
moved between drafts and the titles held.

## Using a real model

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...
```

```python
from llm import AnthropicLLM
llm = AnthropicLLM(model="claude-opus-4-8", temperature=1.0)
```

Swap the `MockLLM(...)` construction in either demo. What a real model writes is
executed in a restricted namespace with an import block, in `bpp_amortized.parse`.
That is a weak sandbox and I would not trust it with a live model on a machine I
cared about.

For a study rather than a demo: pin a dated model snapshot, fix and report the seed,
run several repetitions. One run is not evidence.

## The case study

The paper asks what a prompt should carry besides the candidate: scores, a reflection,
both. `case_study/` holds the runs that answer it for one task, online bin packing,
with the loop of `search.py`. Three prompts differ in one thing at a time: the
candidate alone (`C`), the candidate with scores (`CS`), and both plus a reflection
written by a second call (`CSR`). I wrote the design down in
[`case_study/PREREG.md`](case_study/PREREG.md) before the runs that count.

```bash
python3 case_study/analyze.py case_study/runs/ext60
```

```
== openai:gpt-6.2-sol   runs per variant: {'C': 10, 'CS': 10, 'CSR': 10}
variant  train: q1 / median / q3      held out: median  at half the steps   calls    tokens in+out     USD  invalid  r
C          3.85 /   4.04 /   4.25%          4.42%             4.11%               600   162923+34468     0.671        
CS         3.73 /   4.14 /   4.26%          4.64%             4.31%               600   313396+197230    2.599        
CSR        4.15 /   4.26 /   4.35%          4.74%             4.31%              1196   657350+203944    3.354        
   each proposal against the heuristic it was made from (median of the runs; worse per run in brackets):
   C    better   3%  equal   0%  worse  97%  invalid   0%   [97, 97, 93, 97, 93, 97, 95, 97, 93, 97]   median loss of 
   CS   better  10%  equal  25%  worse  62%  invalid   0%   [53, 58, 57, 28, 67, 77, 85, 48, 88, 78]   median loss of 
   CSR  better   5%  equal  38%  worse  56%  invalid   0%   [57, 37, 48, 73, 69, 48, 60, 68, 50, 55]   median loss of 
```

With scores in the prompt the share of proposals that are worse than their parent
falls from 97% to 62%, and after 60 proposals the final heuristics cannot be told
apart. `runs/noLLM` holds the same search without a model and `runs/gp` holds genetic
programming with 5,000 evaluations, which ends below every prompt.
`case_study/make_paper_assets.py` builds the paper's table and its two figures from
these files.

To run it again you need your own API keys. `case_study/run_all.py` sends one step of
each prompt first and refuses to launch if that step fails.

## A note on the word semantic

It is used here in the structural sense: which representation conditions the next
sample. Nothing in this repository understands, reasons or believes. Each operator
samples from a distribution conditioned on a prompt, and everything the code reports
is about what came out and whether it validated.

## License

MIT, see `LICENSE`. If you use this code, cite the paper and the repository
(`CITATION.cff`).
