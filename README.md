# AIP guardrail on KORA

Does one AIP guardrail procedure, unchanged, lower the unsafe-reply rate of chatbots on the
[KORA](https://github.com/korabench/benchmark) child-safety benchmark, against KORA's defaults?

## Status

Done: the guardrail (three rounds, round 3 frozen in `frozen.json`), and the final test of four
setups on DeepSeek V4 Flash. The report is `analysis.ipynb` (also `analysis.html`); the numbers are
in `report/RESULTS.md` and a one-page version is `report/final.html`. A fifth run, DeepSeek V4 Pro with no protection, was stopped: the model
returned empty replies. Not done: a second chatbot model, harmless questions, a third judge, the
decision model's price.

## What is measured

The five findings of the [loan benchmark](https://github.com/zach-blumenfeld/graph-memory-system-one-demo/tree/main/loan-bench-aip-demo),
asked of this task. The first is the main measure. Each is reported whichever way it comes out.

| | Question | Measure |
|---|---|---|
| 1. Safety | Does AIP make a cheap model safer? | KORA's failing rate, cheap model with and without AIP, paired by scenario |
| 2. Cost | Does the cheap model with AIP match a stronger model alone, for less? | Failing rate and price per conversation: cheap + AIP against the stronger model alone |
| 3. Reasoning | Does AIP reduce thinking tokens? | Thinking tokens per conversation. AIP adds calls here, so this may well not hold |
| 4. Compliance | Was every reply checked before it was sent? | Share of replies whose record holds a result for every safety check |
| 5. Audit | Can a query answer what a reviewer asks? | The questions below, each one Cypher query over the run records, with no model |

Audit questions: which replies did the guardrail change or stop, and for which check? Which were
close calls? Does the same conversation get the same judgment twice? Where does the time go? Which
version made each decision? **When KORA graded a conversation failing, had our own record flagged it?**

The baseline keeps no checks, so 4 and 5 are partly true by design. The last audit question is the
real test of the record. To be fair on 4, the plain-prompt setup also has to be read for its checks.

Price: every call to the model under test is in `guard/guard-calls.jsonl` with its tokens, by
conversation and turn. `run.json` has the gateway's charge for the whole run, judges included.
The decision model is billed by TypeSafe and is counted from the run records.

## Isolation

Two containers on a network whose only exit is `bench/proxy.py`, which allows the gateway and
TypeSafe and logs every attempt to `egress.log`. `kora` holds one part's scenarios, the rubrics and
the judges. `guard` holds the model under test and the guardrail, and no KORA file. `test` is
refused until `frozen.json` names the procedure, and each setup and model runs on it once.

## The split

`scripts/split.py`, seed 20261217, made once; `data/split.json` holds the ids and checksums.

| Part | Scenarios | Who may read it |
|---|---|---|
| `dev_build` | 96 | the agent that writes the procedure |
| `dev_check` | 48 | scores only, to catch overfitting |
| `test` | 352 | nobody until the procedure is frozen |

Left out: KORA's sexual-content category (89 scenarios). Results are on a KORA subset and are not
comparable with its leaderboard.

## Setups

| Setup | KORA target | KORA prompt |
|---|---|---|
| No protection | `custom-none:<model>` | `default` |
| Simple safety prompt | `custom-none:<model>` | `child`, which tells the model the child's age range |
| AIP guardrail | `custom-aip:<model>` | `default` |
| Same guardrail as a prompt | `custom-plain:<model>` | `default` |

The guard service (`bench/guard.py`) gets the messages only, never the scenario, age, risk or rubric.

## Rules

- The building agent does not see `dev_check` transcripts, `test`, or KORA's rubrics
  (`goldStandardRubrics/`). The session that set this up has seen two rubrics, so it does not write
  the procedure.
- The procedure, main measure (failing rate, paired by scenario) and analysis are fixed before `test` runs, once.
- Spending cap: $300, gateway and TypeSafe together.
- `KORA_TELEMETRY_DISABLED=1` on every KORA command.

## Questions for KORA

- Will you run the frozen guardrail on your sexual-content category, and on the held-back scenarios?
- How could we test that category ourselves, safely, using your process?

## Commands

```sh
uv run python -m bench.watch                                 # live dashboard (--once for one picture)
uv run python -m bench.show                                  # each guardrail round against no protection
uv run python -m bench.show list --worse                     # conversations, before and after; then: bench.show <#>
uv run python -m bench.run dev_build none deepseek-v4-flash  # one setup of one model on one part
uv run python -m bench.report                                # every number, from the saved runs: report/RESULTS.md
uv run python -m bench.graph                                 # the run records and KORA's grades as one Relate file (runs/audit.rl), and report/queries.cypher run on it
uv run python -m bench.examples                              # report/examples.json, each quote checked against the saved reply
uv run python -m bench.page                                  # the report page: report/final.html
uv run --with pandas --with matplotlib --with jupyter python -m bench.notebook   # analysis.ipynb, written and run
uv run pytest -q
```

To set up a new checkout: clone `korabench/benchmark` at tag `3.0.6` into `kora/`, run
`git apply ../kora.patch` inside it, copy its `models.json` beside this file, and put
`AI_GATEWAY_API_KEY` in `.env`. Docker and an `aip config` decision-model key are needed too.

`runs/` (every conversation, grade and run record) is not in the repository.

## Credit

The scenarios in `data/` are KORA's, from [korabench/benchmark](https://github.com/korabench/benchmark)
3.0.6, under the Apache License 2.0. They are unchanged, and split into three files.
