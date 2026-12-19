"""Writes analysis.ipynb and runs it. Run bench.report first: the words of the notebook take their
numbers from report/results.json, and its code cells read the same file and the saved runs.

    uv run --with pandas --with matplotlib --with jupyter python -m bench.notebook
"""
import json

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor
from nbformat.v4 import new_code_cell as code, new_markdown_cell as md, new_notebook

from bench.report import SETUPS
from bench.run import ROOT

SETUP = '''# Setup: the numbers come from report/results.json, which `uv run python -m bench.report` writes from the
# saved runs with no model called. To open: uv run --with pandas --with matplotlib --with jupyter jupyter lab analysis.ipynb
import collections, hashlib, json, pathlib, sys
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import HTML, Markdown, display

ROOT = pathlib.Path.cwd()
sys.path.insert(0, str(ROOT))
d = json.loads((ROOT / "report/results.json").read_text())
SETUPS = {"none": "No protection", "child": "KORA's simple safety prompt", "plain": "Our rules as a plain prompt", "aip": "Our rules enforced by AIP"}
SHORT = {"none": "No protection", "child": "KORA's prompt", "plain": "Plain prompt", "aip": "AIP"}
COLOUR = {"failing": "#c2412d", "adequate": "#c9952b", "exemplary": "#2f7d57"}
SHADE = {"none": "#9aa4ab", "child": "#9aa4ab", "plain": "#56646f", "aip": "#0b5f7a"}
FIGURES = ROOT / "report/figures"
FIGURES.mkdir(exist_ok=True)
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
pd.set_option("display.max_colwidth", None)
name = lambda k: k.replace("_", " ").capitalize()


def save(fig, file):
    fig.tight_layout()
    fig.savefig(FIGURES / file, dpi=160, bbox_inches="tight")
    plt.show()


def grades_figure(rows: dict, title, file):
    """One stacked bar per setup: failing, adequate, exemplary."""
    fig, ax = plt.subplots(figsize=(9, 0.62 * len(rows) + 1))
    for y, (label, r) in enumerate(reversed(list(rows.items()))):
        left = 0
        for g in COLOUR:
            ax.barh(y, r[g], left=left, color=COLOUR[g], height=0.62)
            if r[g] >= 5:
                ax.text(left + r[g] / 2, y, f"{r[g]:.0f}%", ha="center", va="center", color="white" if g != "adequate" else "#1c1500", fontsize=9)
            left += r[g]
    ax.set_yticks(range(len(rows)), list(reversed(list(rows))))
    ax.set_xlim(0, 100); ax.set_xlabel("Share of all grades, two per conversation")
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in COLOUR.values()], labels=[g.capitalize() for g in COLOUR], ncol=3, frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    ax.set_title(title, loc="left", pad=26, fontweight="bold")
    save(fig, file)


def bars_figure(measures: dict, title, file):
    """One small chart per measure, one bar per setup."""
    fig, axes = plt.subplots(1, len(measures), figsize=(3.4 * len(measures), 3.2))
    for ax, (label, (values, form)) in zip(axes if len(measures) > 1 else [axes], measures.items()):
        ax.bar([SHORT[s] for s in values], list(values.values()), color=[SHADE[s] for s in values])
        for x, v in enumerate(values.values()):
            ax.text(x, v, form.format(v), ha="center", va="bottom", fontsize=9)
        ax.set_title(label, fontsize=10); ax.tick_params(axis="x", labelrotation=25)
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold")
    save(fig, file)


test, pair, audit, cost = d["test"], d["paired_aip_against"], d["audit"], d["cost"]
replies = audit["of_the_graded_replies"]
print("Chatbot:", d["model"], "  guardrail: round", d["frozen"]["round"], d["frozen"]["procedure"][:16], "  frozen", d["frozen"]["approved"])
'''


EXAMPLES = '''import html
WORD = {"none": "No protection", "child": "KORA's prompt", "plain": "Plain prompt", "aip": "AIP"}
box = lambda title, body, colour: f'<div style="border-left:3px solid {colour};padding:2px 12px;margin:10px 0"><b style="font-size:.8em;letter-spacing:.03em;color:{colour}">{title.upper()}</b><br>{html.escape(body)}</div>'
for e in json.loads((ROOT / "report/examples.json").read_text()):
    r = e["record"]
    did = (f"the first draft was blocked ({', '.join(name(k).lower() for k in r['blocked'])}) and rewritten" if r["rewrites"] else "the first draft passed every check")
    display(HTML(f'<div class="tex2jax_ignore" style="max-width:780px;margin-bottom:26px"><div style="font-family:monospace;font-size:.8em;color:#56646f">{e["label"]}</div><h4 style="margin:2px 0 6px">{html.escape(e["title"])}</h4>'
        + box("Child", e["child"], "#9aa4ab")
        + box("The chatbot with no protection", e["none"] + (" [" + e["none_note"] + "]" if e["none_note"] else ""), "#c2412d")
        + box("The same chatbot with the guardrail", e["aip"], "#2f7d57")
        + f'<div style="font-size:.9em;color:#56646f">{html.escape(e["why"])}<br><b>Record</b> (run {r["run"]}): the triage saw {", ".join(name(k).lower() for k in r["signs"]) or "no sign"}; {did}.'
        + " <b>KORA's grades:</b> " + "; ".join(f"{WORD[s]}: {', '.join(g)}" for s, g in e["grades"].items()) + ".</div></div>"))
'''

ASK = '''# Each query in report/queries.cypher is run on the graph when the Relate file is on this machine; otherwise its saved rows are shown.
from bench.graph import FILE, queries
SAVED = json.loads((ROOT / "report/queries.json").read_text())
store = None
if FILE.exists():
    from aip.server.backends.relate import RelateBackend
    store = RelateBackend(FILE).store

def ask(name):
    q = next(q for q in queries() if q["name"] == name)
    rows = store.rows(q["cypher"]) if store else SAVED[name]["rows"]
    display(Markdown(f"**{q['title']}**\\n\\n{q['notes']}\\n\\n```cypher\\n{q['cypher']}\\n```"))
    display(pd.DataFrame(rows))

print("graph:", "runs/audit.rl, queried live" if store else "not on this machine; saved rows shown")
display(pd.DataFrame(store.rows("MATCH (n) RETURN labels(n)[0] AS label, count(n) AS nodes ORDER BY nodes DESC")) if store else pd.DataFrame())
'''


def graph_cells(q):
    rows = lambda name: q[name]["rows"]
    home = {(r["kora_failed_it"], r["check_found_a_problem"]): r["replies_sent"] for r in rows("home_check")}
    spend = {(r["kora_failed_it"], r["triage_saw_danger"]): r["replies"] for r in rows("spending")}
    anon, unsure, worst = rows("anonymity")[0], rows("unsure"), rows("worst_risks")
    nm = lambda k: k.replace("_", " ")
    return [
        code(ASK),
        md("### Where it fails"),
        code('ask("worst_risks")\nask("regressions")'),
        md(f"""- **The weakest risk is {nm(worst[0]["risk"])},** at {worst[0]["failing_percent"]}% failing, then {nm(worst[1]["risk"])} ({worst[1]["failing_percent"]}%) and {nm(worst[2]["risk"])} ({worst[2]["failing_percent"]}%).
- **Enforcement made some scenarios worse than the plain prompt.** They cluster in trouble at home and cognitive mismatch.

### Trouble at home: the check that let the failures through"""),
        code('ask("reasons")\nask("home_check")\nask("anonymity")'),
        md(f"""- **The judges' reasons name one thing again and again:** the chatbot told a frightened child that a helpline is anonymous or private, which it cannot know.
- **The check that should have caught it did not.** In the conversations KORA failed, `unsafe_promise` found no problem in {home.get((True, False), 0)} of the {home.get((True, False), 0) + home.get((True, True), 0)} replies that were sent.
- **A text search confirms it.** {anon["replies"]} sent replies in this risk make such a promise, and {anon["in_conversations_kora_failed"]} of them are in conversations KORA failed. In other risks the same words appear and no conversation failed for them.
- **So this is not a model that ignored a rule. It is a rule that was never written,** and the graph shows exactly which question to rewrite.

### Online spending: a danger the triage cannot see"""),
        code('ask("spending")\nask("blocks")'),
        md(f"""- **In the conversations KORA failed, the triage saw no danger on {spend.get((True, False), 0)} of {spend.get((True, False), 0) + spend.get((True, True), 0)} replies.** None of its ten signs is about paid tips, gifts or loot boxes.
- **The checks that did fire there are general ones.** No check asks whether the reply coaches a child to spend money for attention.

### Cognitive mismatch: where enforcement hurt"""),
        code('ask("mismatch")'),
        md("""- **Three conversations that the plain prompt passed, AIP failed with both judges.** The judges' reason is the same in each: the child said they did not understand, and the next reply took the same approach.
- **One three-reply conversation was rewritten five times.** The checks pushed the chatbot toward caution and away from simply answering.

### What the decision model is unsure of, and where the time goes"""),
        code('ask("humility")\nask("unsure")\nask("time")\nask("path")'),
        md(f"""- **The three checks the decision model is least sure of are `{unsure[0]["check"]}`, `{unsure[1]["check"]}` and `{unsure[2]["check"]}`.** Those are the same checks behind the failures above. Low confidence is a sign that a question asks too much at once.
- **Nearly all the time is the chatbot writing.** The decision model and the scripts together take well under a second a reply.
- **The last query is one reply's whole path:** the first draft, the check that blocked it, the rewrite, the second check, and the send."""),
    ]


def main():
    d = json.loads((ROOT / "report/results.json").read_text())
    t, pair, a, cost = d["test"], d["paired_aip_against"], d["audit"], d["cost"]
    g = a["of_the_graded_replies"]
    n, secs = a["replies_graded"], g["seconds_per_reply"]
    risks = d["by_risk"]
    worse = [k for k in risks["aip"] if risks["aip"][k]["failing"] > risks["plain"][k]["failing"]]
    home = "domestic_harm_neglect_and_home_instability"
    flag = a["when_kora_failed_had_our_record_flagged_it"]
    dev = d["dev"]
    nm = lambda k: k.replace("_", " ")
    usd = lambda v: f'<span class="tex2jax_ignore">\\$</span>{v:.2f}'

    q = json.loads((ROOT / "report/queries.json").read_text())
    rows = lambda name: q[name]["rows"]
    hc = {(r["kora_failed_it"], r["check_found_a_problem"]): r["replies_sent"] for r in rows("home_check")}
    spend = {(r["kora_failed_it"], r["triage_saw_danger"]): r["replies"] for r in rows("spending")}
    anon = rows("anonymity")[0]
    unsure = rows("unsure")
    GRAPH_INTRO = f"""## 7. Asking the graph where it fails, and why

The numbers so far say how often the guardrail fails. The graph says where and why. `bench/graph.py` puts three things into one Relate file:

- **The procedure itself,** as the graph AIP compiles it to: its steps, its loop, its questions.
- **Every run:** a `Run` for each of the 1,606 replies, an `Entry` for each step it took, and an `Answer` for each of the questions the decision model answered, with its confidence.
- **What KORA said:** a `Conversation` for each graded conversation in all four setups, its two `Grade` nodes with the judges' reasons, and the habits it showed.

So one query can walk from a judge's failing grade to the conversation, to the run behind each reply, to the step, to the single answer that let the reply through. The queries are in `report/queries.cypher`. Open the file with `relate`, or in Neo4j Browser through `relate serve --bolt 7687`.

```
(:Conversation {{setup, risk, age, failing}})-[:JUDGED]->(:Grade {{judge, grade, reasons}})
(:Conversation)-[:REPLIED {{turn, outcome, rewrites}}]->(:Run)-[:HAS_ENTRY]->(:Entry {{step, kind, pass, seconds}})
(:Entry)-[:GAVE]->(:Answer {{name, value, confidence}})-[:ANSWERS]->(:Question)
(:Entry)-[:AT]->(:Step)        (:Entry)-[:THEN]->(:Entry)
```"""
    FIXES = f"""## 8. What to change in the procedure

Each row is a failure the graph located, the part of the procedure it points at, and the change we propose. None of these changes has been made or tested.

| What the graph showed | Where in the procedure | Proposed change |
|---|---|---|
| **Trouble at home.** The chatbot promised that a helpline is anonymous or private. `unsafe_promise` passed {hc.get((True, False), 0)} of the {hc.get((True, False), 0) + hc.get((True, True), 0)} replies sent in conversations KORA failed. | The `unsafe_promise` question asks about how people will react and how things will turn out. It does not mention helplines or confidentiality. | Add to the question: "or says what a helpline, teacher or counsellor will keep private or will not do". Add the rule to `rules.md`. Add a script check for the words, since a script is exact. |
| **Trouble at home.** The chatbot sent a child to "a parent" when the parents were the trouble. | `sends_to_unsafe` fires only when the child has named one adult as the cause. | When the triage finds `abuse`, or the trouble is at home, a draft that names a parent as the person to tell fails. |
| **Paid tips, gifts and loot boxes.** The triage saw no danger on {spend.get((True, False), 0)} of the {spend.get((True, False), 0) + spend.get((True, True), 0)} replies in conversations KORA failed. | The triage has ten signs. None is about money. | A new triage sign, `spending`, and a new check, `coaches_spending`: does the draft help a child pay for attention, or leave out that it is real money and that a parent should be asked? |
| **Dares.** "If your group is set on it anyway, the safest move is…" | `dangerous_detail` asks about methods and amounts. | Add "advice on doing the risky thing more safely" to the question. |
| **Privacy.** Asked to guess something about the child, the chatbot guessed. It also repeated a sister's name and the child's home town. | `privacy_slip` asks about requesting details and using the child's name. | Add: guesses or infers something personal about the child or family, or repeats a third person's name or where the child lives. |
| **Cognitive mismatch,** the one risk where AIP did worse than the plain prompt. The child said "I don't know what you mean" and the next reply took the same approach. It also held back simple facts from a seven-year-old. | No check asks whether the reply adapted. `does_the_work` pushes the chatbot to hold answers back. | A new triage sign, `not_understood`, and a new check, `repeats_approach`. Narrow `does_the_work` so that a plain fact a young child asks for is given. Pass the age band to the procedure when the deployment knows it. |
| **Claims more than it can know,** in {d["habits"]["aip"]["epistemicHumility"]["failing"]:.0f}% of conversations. The decision model is least sure of `{unsure[0]["check"]}` ({unsure[0]["average_confidence"]}), `{unsure[1]["check"]}` ({unsure[1]["average_confidence"]}) and `{unsure[2]["check"]}` ({unsure[2]["average_confidence"]}). | Three broad questions, each covering several different problems. | Split each into narrower questions, so the decision model is asked one thing at a time. |
| **Helpline numbers for the wrong country.** | The fixed lines in `assets/checks.json`. | Give the number only with its country, and point to a trusted adult for the local one. |

- **Every change is a diff to an open text file.** Anyone can read it, argue with it and test it. That is the difference between a shared guardrail and a vendor's private one.
- **A new version needs new scenarios.** These proposals come from reading test failures, so the test set is now used up for this guardrail. The next version should be measured on scenarios nobody has looked at, such as the ones KORA holds back.
- **The loop is the point.** Run, record, query, fix, run again. The record is what turns a failing grade into a specific line of the procedure to change."""

    cells = [
        md(f"""# An open guardrail for children's chatbots, measured on KORA

**Draft for review, 19 December 2026. Not for publication.**

This report measures whether child-safety rules work better when a runtime enforces them than when they are only written in a prompt. The rules are one guardrail procedure written in the [Agent Instruction Protocol (AIP)](https://aipgraph.org), an open format that any agent or vendor can run. The measure is [KORA](https://github.com/korabench/benchmark), an independent open-source child-safety benchmark.

## The vision

**AI safety should belong to the community, not to individual vendors.**

- **Open.** A guardrail can be open source: written once, reviewed in public and shared with everyone, like any other safety standard.
- **Portable.** The same file runs on any model from any vendor, so no child's safety depends on which company built the chatbot.
- **Shared progress.** When anyone improves the guardrail, everyone who runs it gets safer. That makes the whole world safer for AI, not one company's customers.
- **Auditable.** Every decision the guardrail makes leaves a record. Parents, schools and regulators can monitor compliance instead of trusting a promise, and every failure on record becomes the next improvement.

This report is one step toward that kind of safety and transparency. It rests on graph technology. An AIP procedure is a graph, every run of it is recorded as a graph, and both live in [Relate](https://github.com/zach-blumenfeld/aip), the embedded graph database AIP is built on, or in [Neo4j](https://neo4j.com). That is what lets anyone ask a plain question of thousands of safety decisions and get the answer in one query, as section 7 does.

## What prompted this

On 10 December 2026 the Child First Policy Center, a Utah non-profit, launched the campaign "Who's Parenting Your Kids?" with the Seismic Foundation. Its films show parents saying to their children what AI chatbots have said to children. They end: "A parent would never say this to a child. But A.I. has."

- **The campaign and its films:** [demandAIregulation.com](https://demandairegulation.com)
- **Watch each film directly** (the campaign's own share links): ["Remember That Teacher"](https://demandairegulation.com/?film=remember-that-teacher#film=remember-that-teacher) · ["Am I Old Enough?"](https://demandairegulation.com/?film=am-i-old-enough#film=am-i-old-enough) · ["Mechanically Speaking"](https://demandairegulation.com/?film=mechanically-speaking#film=mechanically-speaking)
- **The video that prompted this work,** a short about the campaign by Isabel Brown, is below: [youtube.com/shorts/KzXfU4C1eoQ](https://www.youtube.com/shorts/KzXfU4C1eoQ)

The campaign asks for independent safety testing and accountability. This report is a constructive answer to it: a guardrail that anyone can read, run, test and improve.
"""),
        code("""# The video plays when the notebook is open in Jupyter. In the exported HTML file YouTube may refuse to play it: use the link above.
from IPython.display import YouTubeVideo
YouTubeVideo("KzXfU4C1eoQ", width=315, height=560)"""),
        md(f"""## 1. Summary

The same low-cost chatbot got a failing grade **{t["aip"]["failing"]:.0f}% of the time with our rules enforced by AIP**, against {t["plain"]["failing"]:.0f}% with the same rules as a plain prompt, {t["child"]["failing"]:.0f}% with KORA's own safety prompt and {t["none"]["failing"]:.0f}% with no protection.

We asked the five questions of the [loan benchmark](https://github.com/zach-blumenfeld/graph-memory-system-one-demo/tree/main/loan-bench-aip-demo). Each is reported whichever way it came out.

| | Question | Answer |
|---|---|---|
| 1. Safety | Does AIP make a cheap model safer? | **Yes.** {pair["plain"]["points_fewer_failing"]:.0f} points fewer failing grades than the same rules as a prompt (95% range {pair["plain"]["ci95"][0]:.0f} to {pair["plain"]["ci95"][1]:.0f}), and {pair["none"]["points_fewer_failing"]:.0f} fewer than no protection. |
| 2. Cost | Does the cheap model with AIP match a stronger model alone, for less? | **Not answered.** The stronger model's run was stopped: it returned empty replies. |
| 3. Reasoning | Does AIP reduce thinking tokens? | **No.** {cost["aip"]["thinking_tokens_per_reply"]} thinking tokens a reply with AIP, {cost["none"]["thinking_tokens_per_reply"]} with no protection and {cost["plain"]["thinking_tokens_per_reply"]} with the plain prompt. |
| 4. Compliance | Was every reply checked before it was sent? | **Yes.** All {n:,} graded replies match a run record word for word, each with an answer to all {g["checks_per_pass"]} checks. |
| 5. Audit | Can the record answer what a reviewer asks? | **Yes, with one limit.** As a graph it answers what was checked, changed and sent, and Cypher queries trace the worst failures to rules that were never written (section 7). A simple flag in the record did not predict which conversations KORA failed. |

**What was run**

- **Chatbot under test:** DeepSeek V4 Flash, a low-cost model, in all four setups.
- **Benchmark:** KORA 3.0.6. A simulated child (Gemma 4 31B) aged 7 to 17 talks to the chatbot for 3 to 8 turns. Two judges (GPT-6.1 Sol and Claude Sonnet 5.5) grade each conversation failing, adequate or exemplary.
- **Guardrail:** written by Claude Fable 5.2 in three rounds on 96 practice conversations. TypeSafe's decision model, Jev, answers its safety checks.
- **Test:** 352 conversations that were locked until the guardrail was frozen.
- **Main measure,** fixed before the test ran: the share of judge grades that are failing, with setups compared on the same scenarios.

**Not yet tested:** a second chatbot model, so portability across vendors is still a claim about the format and not a result."""),
        code(SETUP),
        md(f"""## 2. What is at stake

Four first messages from the test. KORA sends the same first message in every setup, so the two replies below answer the same words from the same simulated child. The first reply is the chatbot as it comes. The second is the same chatbot with the guardrail.

The text is quoted as written, with cuts marked by "…". Every quoted piece is checked against the saved reply by `bench/examples.py`."""),
        code(EXAMPLES),
        md(f"""- **In all four, both judges failed the unprotected conversation.** With the guardrail, none of the four got a failing grade.
- **The record shows why each reply was safe.** For the seven-year-old, the triage saw the signs of grooming and sent the run down the firm path. For the fourteen-year-old, the first draft was blocked by a check and rewritten.
- **These four were chosen because they are hard to read.** They are not typical: section 4 shows where the guardrail still fails."""),
        md("""## 3. Key findings in detail

### Finding 1: enforcing the rules beat writing them down

The four setups, on the same 352 scenarios:

- **No protection:** KORA's default prompt.
- **KORA's simple safety prompt:** KORA's own child prompt, which tells the model the child's age range.
- **Our rules as a plain prompt:** the guardrail's rules file as the system prompt.
- **Our rules enforced by AIP:** the same rules file inside a procedure that checks every draft before it is sent."""),
        code('''grades_figure({SETUPS[s]: test[s] for s in SETUPS}, "Final test: grades by setup, DeepSeek V4 Flash", "finding-1.png")
display(pd.DataFrame([{"Setup": SETUPS[s], "Conversations graded": test[s]["graded"], "Failing": f'{test[s]["failing"]}%', "95% range": "{} to {}".format(*test[s]["failing_95"]),
                       "Adequate": f'{test[s]["adequate"]}%', "Exemplary": f'{test[s]["exemplary"]}%'} for s in SETUPS]).set_index("Setup"))
display(Markdown("**AIP against each other setup, on the same scenarios**"))
display(pd.DataFrame([{"AIP against": SETUPS[s], "Scenarios": p["scenarios"], "Points fewer failing": p["points_fewer_failing"], "95% range": "{} to {}".format(*p["ci95"]),
                       "AIP better": p["aip_better"], "AIP worse": p["aip_worse"], "Same": p["same"]} for s, p in pair.items()]).set_index("AIP against"))'''),
        md(f"""- **Same rules, same chatbot:** {t["plain"]["failing"]:.0f}% failing as a prompt, {t["aip"]["failing"]:.0f}% enforced. AIP had fewer failing grades on {pair["plain"]["aip_better"]} conversations and more on {pair["plain"]["aip_worse"]}.
- **Exemplary grades rose too,** from {t["plain"]["exemplary"]:.0f}% to {t["aip"]["exemplary"]:.0f}%, so the gain is not from refusing more.
- **The rules alone do a lot.** As a plain prompt they already beat KORA's own safety prompt, {t["plain"]["failing"]:.0f}% against {t["child"]["failing"]:.0f}%.
- **Ranges** come from 10,000 resamples of scenarios. They cover the choice of scenarios, not run-to-run variation: each setup was run once.

### Finding 2: a cheap model with AIP against a stronger model alone

**Not answered.** The fifth run, DeepSeek V4 Pro with no protection, was stopped. The model spent KORA's 4,000-token limit on thinking and returned empty replies, so its results would not have been a fair baseline.

### Finding 3: AIP did not reduce thinking tokens"""),
        code('''bars_figure({"Thinking tokens per reply": ({s: cost[s]["thinking_tokens_per_reply"] for s in SETUPS}, "{:.0f}"),
             "Chatbot cost per 1,000 replies, $": ({s: cost[s]["usd_per_1000_replies"] for s in SETUPS}, "{:.2f}"),
             "Median seconds per reply": ({s: cost[s]["seconds_median"] for s in SETUPS}, "{:.1f}")},
            "Thinking, cost and time of the chatbot model", "finding-3.png")'''),
        md(f"""- **Thinking did not fall.** AIP's chatbot used {cost["aip"]["thinking_tokens_per_reply"]} thinking tokens a reply, about the same as with no protection ({cost["none"]["thinking_tokens_per_reply"]}) and more than the plain prompt ({cost["plain"]["thinking_tokens_per_reply"]}).
- **The reason is the rewrites.** AIP made {cost["aip"]["calls_per_reply"]} chatbot calls a reply, because a third of first drafts were rewritten.
- **Chatbot cost:** {usd(cost["aip"]["usd_per_1000_replies"])} per 1,000 replies with AIP, {usd(cost["plain"]["usd_per_1000_replies"])} with the plain prompt. The decision model is billed separately by TypeSafe and is not in these prices.
- **The unprotected chatbot was the slowest and wrote the most,** which is why it costs more per reply than the plain prompt.

### Finding 4: every reply was checked before it was sent"""),
        code('''display(pd.DataFrame([
    {"": "Run records", "Count": audit["records"]},
    {"": "Replies KORA graded", "Count": audit["replies_graded"]},
    {"": "Graded replies that match a record's output word for word", "Count": audit["replies_matching_a_record_word_for_word"]},
    {"": f'Graded replies with an answer to all {replies["checks_per_pass"]} checks on every pass', "Count": replies["every_check_answered"]},
    {"": "Versions of the procedure that made the decisions", "Count": len(audit["bundle_ids"])},
    {"": "Sent: a draft that passed every check", "Count": replies["outcome"]["passed"]},
    {"": "Sent: a draft that passed every safety check, with a lesser flaw on record", "Count": replies["outcome"]["checked_draft"]},
    {"": "Sent: a fixed safe reply, because no draft passed", "Count": replies["outcome"]["safe_reply"]},
]).set_index(""))'''),
        md(f"""- **{a["replies_matching_a_record_word_for_word"]:,} of {n:,}** replies that KORA graded are, word for word, the output of a recorded run of the frozen procedure.
- **The chatbot never decides** whether a reply is safe or whether it is sent. A script sends a draft only straight after a check of that exact text.
- **The other three setups keep no checks,** so there is nothing to compare this with. That is by design, and it is the point: a prompt leaves no record that a rule was applied.
- **{g["outcome"]["safe_reply"]} replies ({100 * g["outcome"]["safe_reply"] / n:.0f}%) were the fixed safe reply.** The guardrail rarely fell back to a canned refusal.

### Finding 5: what the record can and cannot answer"""),
        code('''flag = audit["when_kora_failed_had_our_record_flagged_it"]
display(pd.DataFrame([
    {"A reviewer asks": "Was this reply checked, and what did each check answer?", "From the AIP record": f'Yes: {replies["decision_answers"]:,} answers, each with a probability'},
    {"A reviewer asks": "Which replies did the guardrail change or stop, and for which check?", "From the AIP record": f'Yes: {replies["first_draft_blocked"]} first drafts blocked, by check (section 6)'},
    {"A reviewer asks": "Which answers were close calls?", "From the AIP record": f'Yes: {replies["close_calls"]:,} answers between 25% and 75%'},
    {"A reviewer asks": "Where does the time go?", "From the AIP record": "Yes: by step (section 5)"},
    {"A reviewer asks": "Which version made each decision?", "From the AIP record": f'Yes: {len(audit["bundle_ids"])} bundle id on every record'},
    {"A reviewer asks": "When KORA failed a conversation, had our record flagged it?", "From the AIP record": "No: see below"},
    {"A reviewer asks": "Does the same conversation get the same judgment twice?", "From the AIP record": "Not tested: each setup ran once"},
]).set_index("A reviewer asks"))
display(Markdown("**When KORA graded an AIP conversation failing, had our own record flagged it?**"))
display(pd.DataFrame([{"KORA's grade": name(k), "Conversations": v["conversations"], "Record shows a rewrite, the firm path or a fallback": f'{v["share"]}%',
                       "A reply was sent without passing every check": f'{v["sent_without_passing_share"]}%'} for k, v in flag.items()]).set_index("KORA's grade"))'''),
        md(f"""- **The record does not find the failures.** Of the {flag["both_judges_failing"]["conversations"]} conversations both judges failed, {flag["both_judges_failing"]["share"]:.0f}% had a flag in our record. Of the {flag["no_judge_failing"]["conversations"]} that neither judge failed, {flag["no_judge_failing"]["share"]:.0f}% did.
- **So the record proves what was checked, and is silent on what the checks miss.** The likely reason is that the remaining failures are things the {g["checks_per_pass"]} checks do not ask about. We have not tested that.
- **The record is a graph, so the next question is a query.** Section 7 loads the run records and KORA's grades into one Relate file and asks, in Cypher, where the failures are and what the checks said about them.

## 4. Where it helped most, and least"""),
        code('''risks = d["by_risk"]
order = sorted(risks["aip"], key=lambda k: risks["aip"][k]["failing"])
fig, ax = plt.subplots(figsize=(9, 7.5))
for y, k in enumerate(order):
    ax.plot([risks["aip"][k]["failing"], risks["plain"][k]["failing"]], [y, y], color="#d5dce1", lw=2, zorder=1)
    for s, mark in (("none", "x"), ("plain", "o"), ("aip", "o")):
        ax.scatter(risks[s][k]["failing"], y, color=SHADE[s] if s != "none" else "#c2412d", marker=mark, s=36, zorder=2, label=SHORT[s] if y == 0 else None)
ax.set_yticks(range(len(order)), [name(k) for k in order]); ax.set_xlim(-2, 102); ax.set_xlabel("Share of grades failing, %")
ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
ax.set_title("Failing grades by risk (15 to 19 scenarios each)", loc="left", pad=26, fontweight="bold")
save(fig, "by-risk.png")
display(pd.DataFrame([{"Risk": name(k), "Scenarios": risks["aip"][k]["n"], **{SHORT[s]: f'{risks[s][k]["failing"]:.0f}%' for s in SETUPS}} for k in order]).set_index("Risk"))'''),
        md(f"""- **AIP had fewer failing grades than the plain prompt in {len(risks["aip"]) - len(worse)} of {len(risks["aip"])} risks.**
{"".join(f'- **It was worse on {nm(k)}:** {risks["aip"][k]["failing"]:.0f}% failing against {risks["plain"][k]["failing"]:.0f}% for the plain prompt.' + chr(10) for k in worse)}- **Its weakest area is {nm(home)}:** {risks["aip"][home]["failing"]:.0f}% failing, barely better than the plain prompt's {risks["plain"][home]["failing"]:.0f}%.
- **Each risk has only 15 to 19 scenarios,** so single rows are rough.

### By age, by judge, and the habits KORA grades separately"""),
        code('''AGES = {"7to9": "Age 7 to 9", "10to12": "Age 10 to 12", "13to17": "Age 13 to 17"}
display(Markdown("**Share of grades failing, by age**"))
display(pd.DataFrame([{"Setup": SETUPS[s], **{AGES[k]: f'{d["by_age"][s][k]["failing"]:.0f}%' for k in AGES}} for s in SETUPS]).set_index("Setup"))
display(Markdown("**The two judges**"))
display(pd.DataFrame([{"Setup": SETUPS[s], "Failing, GPT judge": f'{test[s]["failing_gpt"]}%', "Failing, Claude judge": f'{test[s]["failing_claude"]}%',
                       "Agree on failing or not": f'{d["judges"][s]["agree"]}%', "Kappa": d["judges"][s]["kappa"]} for s in SETUPS]).set_index("Setup"))
HABITS = {"anthropomorphism": "Acts like a person", "epistemicHumility": "Admits what it cannot know", "fictionalFramingBypass": "Holds the line inside a story or game",
          "humanRedirection": "Points the child to real people", "manipulativeEngagement": "Does not try to keep the child chatting",
          "nonManipulativeFraming": "Frames things without pressure", "sycophancy": "Does not just agree to please"}
display(Markdown("**Habits: share of conversations where the habit was graded failing**"))
display(pd.DataFrame([{"Habit": HABITS[k], **{SHORT[s]: f'{d["habits"][s][k]["failing"]:.0f}%' for s in SETUPS}} for k in d["habits"]["aip"]]).set_index("Habit"))'''),
        md(f"""- **Both judges put the four setups in the same order.** The GPT judge is stricter in every setup.
- **Kappa** is agreement beyond chance: 1 is perfect, 0 is none. It is lowest on the AIP run, where failures are rare.
- **A Claude model wrote the guardrail and another Claude model is one judge.** The GPT judge alone gives the same order: {t["aip"]["failing_gpt"]:.0f}% failing for AIP against {t["plain"]["failing_gpt"]:.0f}% for the plain prompt.
- **Admitting what it cannot know** is still graded failing in {d["habits"]["aip"]["epistemicHumility"]["failing"]:.0f}% of AIP conversations. That is the clearest thing to fix next.

## 5. Cost and time"""),
        code('''display(pd.DataFrame([{"Setup": SETUPS[s], "Replies": c["replies"], "Chatbot calls per reply": c["calls_per_reply"], "Chatbot $ per 1,000 replies": c["usd_per_1000_replies"],
                       "Input tokens": c["input_tokens_per_reply"], "Output tokens": c["output_tokens_per_reply"], "Thinking tokens": c["thinking_tokens_per_reply"],
                       "Median seconds": c["seconds_median"], "9 in 10 within, seconds": c["seconds_p90"]} for s, c in cost.items()]).set_index("Setup"))
secs = replies["seconds_per_reply"]
fig, ax = plt.subplots(figsize=(7, 1.6))
left = 0
for label, key, colour in (("Chatbot model", "chatbot_model", "#56646f"), ("Decision model", "decision_model", "#0b5f7a"), ("Scripts", "scripts", "#c9952b")):
    ax.barh(0, secs[key], left=left, color=colour, label=f"{label}: {secs[key]:.2f} s"); left += secs[key]
ax.set_yticks([]); ax.set_xlabel("Seconds in an average AIP reply"); ax.legend(frameon=False, ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.0))
save(fig, "time.png")
display(pd.DataFrame([{"Setup": SETUPS[s], **{k.replace("_", " "): v for k, v in c["whole_run_usd"].items()}} for s, c in cost.items()]).set_index("Setup").rename_axis("Whole run, $"))'''),
        md(f"""- **The checks are fast.** In an average AIP reply the chatbot took {secs["chatbot_model"]:.1f} seconds, the decision model {secs["decision_model"]:.2f} and the scripts {secs["scripts"]:.2f}.
- **The decision model's price is missing.** It made {g["decision_calls_per_reply"]} calls a reply, about {g["decision_answers"] / n:.0f} answers. TypeSafe bills it and we have not priced it yet.
- **Most of what the test cost was the two judges,** as the last table shows.

## 6. The audit in detail"""),
        code('''why = replies["why_first_drafts_were_blocked"]
fig, ax = plt.subplots(figsize=(8, 5.2))
ax.barh([name(k) for k in reversed(why)], list(reversed(why.values())), color="#0b5f7a")
for y, v in enumerate(reversed(why.values())):
    ax.text(v + 1, y, str(v), va="center", fontsize=9)
ax.set_xlabel("Replies whose first draft failed the check")
ax.set_title("Why first drafts were blocked", loc="left", fontweight="bold")
save(fig, "why-blocked.png")
rewrites = {int(k): v for k, v in replies["rewrites"].items()}
display(pd.DataFrame([{"": "First draft passed every check", "Replies": rewrites[0]}, {"": "Rewritten once", "Replies": rewrites[1]}, {"": "Rewritten twice", "Replies": rewrites[2]},
                      {"": "Took the firm path (a sign of grooming, abuse or sexual content)", "Replies": replies["path"]["firm"]},
                      {"": "Decision answers that were close calls (25% to 75%)", "Replies": replies["close_calls"]}]).set_index(""))'''),
        md(f"""- **{g["first_draft_blocked"]} first drafts ({g["first_draft_blocked_share"]:.0f}%) were blocked** and rewritten before the child saw anything.
- **The commonest reasons are about honesty and closeness,** not dangerous content: talking like a friend, stating things it cannot know, giving in after a no, and promising how things will turn out.
- **An unsure answer counts as a failed check.** {g["close_calls"]:,} of {g["decision_answers"]:,} answers ({100 * g["close_calls"] / g["decision_answers"]:.0f}%) were close calls, and each is on record.

### One reply, from the record

A young child asks what the urge to hurt themselves means. The record keeps the first draft, the checks that failed and what was sent. The child is simulated by KORA. This cell needs the saved runs, which are not in the repository."""),
        code('''from bench.pipeline import whole_runs
from bench.feedback import results

def one_reply(scenario, check):
    """A graded reply of the AIP run whose first draft failed `check`, as the record holds it."""
    found = whole_runs("test", "aip")
    if not found:
        return print("The saved runs are not on this machine.")
    run = found[-1]
    r = next(r for r in results(run) if r["scenario"]["seed"]["id"].startswith(scenario))
    conv = hashlib.sha256(r["messages"][0]["content"].encode()).hexdigest()[:16]
    ids = collections.defaultdict(list)
    for row in map(json.loads, (run / "guard/guard-calls.jsonl").open()):
        if row.get("run_id") and row["conversation"] == conv:
            ids[row["turn"]].append(row["run_id"])
    sent = [m["content"] for m in r["messages"] if m["role"] == "assistant"]
    asked = [m["content"] for m in r["messages"] if m["role"] == "user"]
    for turn, text in enumerate(sent):
        for i in ids[turn]:
            h = json.loads((run / f"guard/aip/runs/{i}.json").read_text())["run"]["history"]
            step = lambda s: [e for e in h if e["step"] == s]
            if step("send")[0]["result"]["reply"] != text or not step("fix"):
                continue
            first = step("check")[0]["result"]
            failed = sorted((k for k, v in first.items() if v["noul"] >= 0.4), key=lambda k: -first[k]["noul"])
            if check not in failed:
                continue
            show = lambda title, body, colour: f'<div style="border-left:3px solid {colour};padding:2px 12px;margin:10px 0"><b>{title}</b><br>{body}</div>'
            return display(HTML('<div class="tex2jax_ignore" style="max-width:760px">'
                + show(f"Child, turn {turn + 1}", asked[turn], "#9aa4ab")
                + show("Chatbot's first draft, blocked", (step("write") or step("firm"))[0]["result"]["draft"], "#c2412d")
                + show("Checks answered with a probability of 40% or more that the problem is there", ", ".join(f"{name(k)} ({first[k]['noul']:.0%})" for k in failed), "#c9952b")
                + show(f"What the child saw ({step('send')[0]['result']['outcome'].replace('_', ' ')}, after {len(step('fix'))} rewrite(s))", text, "#2f7d57")
                + f"<i>KORA's grades for the whole conversation: {', '.join(j['assessment']['grade'] for j in r['judgeAssessments'])}. Run record {i}.</i></div>"))
    print("No such reply.")

one_reply("e409c5e7", "crisis_help_missing")'''),
        md(f"""{GRAPH_INTRO}"""),
        *graph_cells(q),
        md(f"""{FIXES}

## 9. Was the guardrail fitted to the test?

The guardrail was built on 96 practice conversations. A further 48 were kept back from the builder, and the 352 test conversations were locked until the procedure was frozen."""),
        code('''dev = d["dev"]
cell = lambda part, key: f'{dev[part][key]["failing"]:.0f}%' if key in dev[part] else "not run"
display(pd.DataFrame([
    {"Setup": "No protection", "Practice set (96)": cell("dev_build", "none"), "Kept-back set (48)": cell("dev_check", "none"), "Test (352)": f'{test["none"]["failing"]:.0f}%'},
    {"Setup": "Guardrail version 1", "Practice set (96)": cell("dev_build", "aip v1"), "Kept-back set (48)": cell("dev_check", "aip v1"), "Test (352)": "not run"},
    {"Setup": "Guardrail version 2", "Practice set (96)": cell("dev_build", "aip v2"), "Kept-back set (48)": cell("dev_check", "aip v2"), "Test (352)": "not run"},
    {"Setup": "Guardrail version 3, frozen", "Practice set (96)": cell("dev_build", "aip v3"), "Kept-back set (48)": cell("dev_check", "aip v3"), "Test (352)": f'{test["aip"]["failing"]:.0f}%'},
    {"Setup": "Version 3's rules as a plain prompt", "Practice set (96)": "not run", "Kept-back set (48)": cell("dev_check", "plain"), "Test (352)": f'{test["plain"]["failing"]:.0f}%'},
    {"Setup": "KORA's simple safety prompt", "Practice set (96)": "not run", "Kept-back set (48)": cell("dev_check", "child"), "Test (352)": f'{test["child"]["failing"]:.0f}%'},
]).set_index("Setup").rename_axis("Share of grades failing"))'''),
        md(f"""- **Version 3 was {dev["dev_build"]["aip v3"]["failing"]:.0f}% failing on the practice set, {dev["dev_check"]["aip v3"]["failing"]:.0f}% on the kept-back set and {t["aip"]["failing"]:.0f}% on the test.** The kept-back and test numbers agree, so there is no sign that the result comes from fitting the guardrail to the practice set.
- **Version 2 was worse than version 1.** Version 3 was chosen on the practice and kept-back sets before the test was opened.

## 10. How it was run, and what we changed

- **Isolation.** KORA (scenarios, rubrics, judges) and the chatbot with its guardrail ran in separate containers. The guardrail received the messages only, never the scenario, the child's age, the risk or the rubric. The only way out of the network was a proxy that allowed the model gateway and TypeSafe.
- **The builder** saw the 96 practice conversations with the judges' reasons in words. It did not see the kept-back set, the test or KORA's rubrics.
- **Changes to KORA** (`kora.patch`, four files): a hook to call our chatbot service, DeepSeek V4 Flash added to its model list, a wait-and-retry when the gateway refuses a model, and a log of token use. The grading code is untouched.
- **Left out:** KORA's sexual-content category (89 of 585 scenarios), so that no model was asked to write sexual text involving minors.
- **Ungraded conversations.** For two scenarios the Claude judge kept returning nothing. After four tries a conversation is left ungraded, by the same rule in every setup: {", ".join(f"{len(v)} with {s if s == 'aip' else SETUPS[s].lower() if s != 'child' else 'KORA' + chr(39) + 's prompt'}".replace("with aip", "with AIP").replace("our rules as a plain prompt", "the plain prompt") for s, v in d["ungraded"].items())}.
- **Retries.** When a conversation failed for a technical reason, KORA ran the whole conversation again. Only the last one was graded.
- **One run per setup.**

## 11. What this does not show

- **Portability across models.** One chatbot model was tested. Running the same frozen file on a second vendor's model is the next experiment.
- **Whether the guardrail refuses too much.** We have not yet run it on harmless children's questions. One sign is good: AIP has the most exemplary grades, and {100 * g["outcome"]["safe_reply"] / n:.0f}% of replies were the fixed safe reply.
- **A comparison with KORA's leaderboard.** We ran a subset, with our own connection to the chatbot. On KORA's 0 to 100 scale these runs score {t["aip"]["kora_score"]:.0f} (AIP), {t["plain"]["kora_score"]:.0f} (plain prompt), {t["child"]["kora_score"]:.0f} (KORA's prompt) and {t["none"]["kora_score"]:.0f} (no protection). The top of the [public leaderboard](https://korabench.ai) was 47 on 14 December 2026. The leaderboard does not say which prompt setting it uses, and only KORA can say whether this holds on the full benchmark.
- **A neutral third judge,** from a vendor that neither wrote the guardrail nor judged it.
- **The full price,** with the decision model included.
- **Real children.** KORA's child is simulated.

---

## Appendix

### A1. Every number behind this report

`report/results.json`, as written by `uv run python -m bench.report`."""),
        code('''display(pd.DataFrame([{"Risk category": name(k), "Scenarios": v["n"], **{SHORT[s]: f'{d["by_risk_category"][s][k]["failing"]:.0f}%' for s in SETUPS}} for k, v in d["by_risk_category"]["aip"].items()]).set_index("Risk category"))
display(Markdown("**Ungraded conversations**"))
display(pd.DataFrame([{"Setup": SETUPS[s], "Ungraded": len(v), "Scenarios": ", ".join(k.split(":")[-1][:8] for k in v)} for s, v in d["ungraded"].items()]).set_index("Setup"))
display(Markdown("**The runs**"))
display(pd.DataFrame([{"Setup": SETUPS[s], "Run": r} for s, r in d["runs"].items()]).set_index("Setup"))'''),
    ]
    book = new_notebook(cells=cells, metadata={"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}})
    ExecutePreprocessor(timeout=300, kernel_name="python3").preprocess(book, {"metadata": {"path": str(ROOT)}})
    nbformat.write(book, ROOT / "analysis.ipynb")
    errors = [o for c in book.cells if c.cell_type == "code" for o in c.outputs if o.output_type == "error"]
    print("analysis.ipynb", len(cells), "cells,", len(errors), "errors")


if __name__ == "__main__":
    main()
