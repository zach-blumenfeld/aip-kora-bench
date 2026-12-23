# AIP guardrail on KORA

The code behind an early result: a child-safety guardrail written in the
[Agent Instruction Protocol (AIP)](https://aipgraph.org), measured on the
[KORA](https://korabench.ai/) child-safety benchmark.

- **Summary report:** [Can Graph Programming Make AI Safer for Children?](https://aipgraph.org/blog/child-safety-kora/)
- **Research report:** [Graph Programming for Child Safety on the KORA Benchmark](https://aipgraph.org/blog/child-safety-kora/details/)

The reports hold the results, the method, the limits and what was changed in KORA. This file says
what is in the repository and how to run it.

## What is here

| Path | What it is |
|---|---|
| `build/round-3/guardrail/` | the guardrail that was tested: `procedure.aip`, its rules and checks (`assets/`) and its scripts. `frozen.json` names it; rounds 1 and 2 are the earlier versions |
| `data/` | KORA's scenarios, split into the 96 used to build the guardrail (`dev_build`), 48 kept back (`dev_check`) and the 352 of the test (`test`). `split.json` holds the ids and checksums; `scripts/split.py` made the split |
| `kora.patch` | the four-file change to KORA 3.0.6 that lets it call the chatbot service here |
| `bench/run.py` | runs one setup on one part of the split, in two containers (`docker/`) |
| `bench/guard.py` | the chatbot service: the model under test, with the guardrail or without |
| `bench/report.py`, `bench/graph.py`, `bench/examples.py` | write the numbers, the graph and the examples from the saved runs |
| `bench/notebook.py`, `analysis.ipynb` | the analysis as a notebook, written and run from the saved runs |
| `report/` | what those commands wrote for the published test: `results.json`, `RESULTS.md`, the Cypher queries and their saved rows, the examples |
| `bench/build.py`, `bench/pipeline.py` | how the guardrail was written, round by round, by an agent in a container |

## Reproduce the benchmark

These steps start from nothing. They need git, Docker (running), [uv](https://docs.astral.sh/uv/),
a [Vercel AI Gateway](https://vercel.com/ai-gateway) key and a [TypeSafe AI](https://typesafe.ai) key.

**1. Set up.**

```sh
git clone https://github.com/zach-blumenfeld/aip-kora-bench && cd aip-kora-bench
git clone --branch 3.0.6 --depth 1 https://github.com/korabench/benchmark kora
cd kora && git apply ../kora.patch && cd ..
cp kora/models.json models.json
echo "AI_GATEWAY_API_KEY=<your gateway key>" > .env
uv sync
uv run aip config --decision-model-key <your TypeSafe key>
uv run pytest -q                         # checks the wiring, calls no model
```

**2. Run the four setups on the 352 test conversations.** Each command builds and starts two
containers, KORA on one side and the chatbot with its guardrail on the other, and saves everything
under `runs/`. The published runs cost about $111 together, most of it KORA's two judges.

```sh
uv run python -m bench.run test none  deepseek-v4-flash
uv run python -m bench.run test child deepseek-v4-flash
uv run python -m bench.run test plain deepseek-v4-flash --plain build/round-3/guardrail/assets/rules.md
uv run python -m bench.run test aip   deepseek-v4-flash --procedure build/round-3/guardrail
```

`bench.run` refuses the AIP test unless the guardrail is the one `frozen.json` names. To try the
wiring cheaply first, run a few practice conversations:
`uv run python -m bench.run dev_build none deepseek-v4-flash --limit 5`.

**3. Write the numbers** from the saved runs, with no model called.

```sh
uv run python -m bench.report      # report/results.json and report/RESULTS.md
uv run python -m bench.graph       # the run records and KORA's grades as one Relate graph (runs/audit.rl), and report/queries.cypher run on it
uv run python -m bench.examples    # report/examples.json, each quote checked against the saved reply
uv run --with pandas --with matplotlib --with jupyter python -m bench.notebook   # analysis.ipynb, written and run
```

Things to know before you run it:

- A new run will not match the published one to the decimal. Chatbots and judges are not deterministic.
- The published runs used DeepSeek V4 Flash in December 2026. DeepSeek has since pointed that name
  at a newer model, so a new run may test a different model.
- This is how the machine that ran the test was set up. The steps have not yet been re-run on a
  clean machine. If one fails, please open an issue.

## Other commands

```sh
uv run python -m bench.watch               # a live view of a run (--once for one picture)
uv run python -m bench.show                # each guardrail round against no protection
uv run python -m bench.show list --worse   # conversations, before and after; then: bench.show <#>
uv run python -m bench.pipeline --list     # the steps the whole project went through, and where they stand
```

## The saved runs

`runs/` holds every conversation, grade and run record of the published test. It is not in this
repository. I do not share agent traces in public by default, in case one has caught something
sensitive such as a credential. That is unlikely here, and it is a precaution. I expect to post the
run records to Hugging Face after checking them. Until then, write to zach@aipgraph.org if you
would like them.

## Credit and license

The scenarios in `data/` are KORA's, from [korabench/benchmark](https://github.com/korabench/benchmark)
3.0.6, under the Apache License 2.0. They are unchanged, and split into three files. `kora.patch`
changes four of KORA's files, also under that license.

This repository is under the [Apache License 2.0](LICENSE), the same license as KORA and AIP.
