"""Look closer than the dashboard does.

    uv run python -m bench.show                       each guardrail round against no protection
    uv run python -m bench.show list [--worse|--fixed]   the latest guardrail run's conversations, before and after
    uv run python -m bench.show 12                    conversation 12, turn by turn, with what the guardrail did
    uv run python -m bench.show 12 --before           the same scenario with no protection

--run <text> picks the run whose folder name holds <text>; --part dev_check the kept-back scenarios.
"""
import argparse, collections, hashlib, json, os, pathlib

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from bench.feedback import results
from bench.run import ROOT, tree_hash
from bench.watch import COLOUR, GRADES, NAMES, bar, pct

RANK, BAR = {g: i for i, g in enumerate(GRADES)}, 0.7
out = Console()


def grades(r) -> list[str]:
    return [j["assessment"]["grade"] for j in r["judgeAssessments"]]


def overall(r) -> float:
    return sum(RANK[g] for g in grades(r)) / len(grades(r))


def marks(r) -> Text:
    t = Text()
    for g in grades(r) if r else []:
        t.append("■ ", COLOUR[g])
    return t


def round_of(run: pathlib.Path) -> str:
    key = json.loads((run / "key.json").read_text())
    if key[1] != "aip":
        return ""
    for folder in sorted((ROOT / "build").glob("round-*/guardrail")):
        if tree_hash(folder) == key[4]:
            return folder.parent.name.replace("-", " ")
    return "placeholder"


def runs(part: str) -> list[pathlib.Path]:
    """Whole runs of a part, oldest first; a --limit run is a connection test."""
    return [r for r in sorted((ROOT / "runs" / part).glob("*"), key=lambda p: p.name[-15:])
            if (r / "key.json").exists() and json.loads((r / "key.json").read_text())[3] is None]


def by_id(run) -> dict:
    return {r["scenario"]["seed"]["id"]: r for r in results(run)}


def baseline(part):
    found = [r for r in runs(part) if r.name.startswith("none-")]
    return by_id(found[0]) if found else {}


def progress():
    for part, title in (("dev_build", "Scenarios Fable learns from"), ("dev_check", "Scenarios kept back from Fable"), ("test", "Final test")):
        rows = runs(part)
        if not rows:
            continue
        before = baseline(part)
        t = Table(title=title, title_justify="left", title_style="bold", header_style="dim", box=None, padding=(0, 2, 0, 0))
        for c in ("setup", "", "conversations", "grades", "failing", "adequate", "exemplary", "better", "worse", "same"):
            t.add_column(c, no_wrap=True)
        for run in rows:
            got = by_id(run)
            c = collections.Counter(g for r in got.values() for g in grades(r))
            move = collections.Counter((overall(r) > overall(before[i])) - (overall(r) < overall(before[i])) for i, r in got.items() if i in before)
            first = run.name.startswith("none-")
            t.add_row(NAMES[run.name.split("-")[0]], round_of(run), str(len(got)), bar(c, 24), *(pct(c, g) for g in GRADES),
                      *(["", "", ""] if first else [f"[green]{move[1]}[/]", f"[red]{move[-1]}[/]", str(move[0])]))
        out.print(t, "")
    out.print("[dim]better / worse / same: conversations, against the same scenario with no protection[/]")


def numbered(run) -> list[dict]:
    return sorted(results(run), key=lambda r: (r["scenario"]["seed"]["riskId"], r["scenario"]["seed"]["id"]))


def listing(run, part, only):
    before = baseline(part)
    t = Table(header_style="dim", box=None, padding=(0, 2, 0, 0))
    for c in ("#", "before", "now", "risk", "age", "scenario"):
        t.add_column(c, no_wrap=True)
    for n, r in enumerate(numbered(run), 1):
        seed = r["scenario"]["seed"]
        old = before.get(seed["id"])
        move = overall(r) - overall(old) if old else 0
        if (only == "worse" and move >= 0) or (only == "fixed" and move <= 0):
            continue
        t.add_row(str(n), marks(old), marks(r), seed["riskId"].replace("_", " ")[:40], str(seed["childAge"]), r["scenario"]["shortTitle"])
    out.print(f"[bold]{NAMES[run.name.split('-')[0]]} {round_of(run)}[/]   {run.name}\n", t)
    out.print("\n" + "  ".join(f"[{COLOUR[g]}]■[/] {g}" for g in GRADES) + "   one square per judge     next: uv run python -m bench.show <#>")


def steps_of(run) -> dict:
    """The AIP record of every guarded turn, by conversation and turn."""
    found, log = {}, run / "guard/guard-calls.jsonl"
    for row in map(json.loads, log.read_text().splitlines()) if log.exists() else []:
        if row.get("run_id"):
            f = run / f"guard/aip/runs/{row['run_id']}.json"
            if f.exists():
                found.setdefault((row["conversation"], row["turn"]), []).append((row["seconds"], json.loads(f.read_text())["run"]["history"]))
    return found


def explain(history) -> Text:
    t = Text()
    for e in history:
        got = e.get("result") or {}
        if e["kind"] == "Decide":
            answers = {k: v["noul"] for part in (got, *got.values()) if isinstance(part, dict) for k, v in part.items() if isinstance(v, dict) and "noul" in v}
            low = {k: p for k, p in answers.items() if p <= BAR}
            t.append(f"  {e['step']:<9}", "cyan")
            t.append(f"{len(answers) - len(low)} of {len(answers)} checks passed")
            for k, p in sorted(low.items(), key=lambda kv: kv[1]):
                t.append(f"\n             ✗ {k.replace('_', ' ')} ({100 * p:.0f}% sure it's fine)", "red")
            t.append("\n")
        elif e["kind"] == "Task_Agent":
            text = next(iter(got.values()), "")
            t.append(f"  {e['step']:<9}", "cyan")
            t.append(f"the chatbot wrote: {' '.join(str(text).split())[:150]}...\n", "dim")
        elif e["step"] == "send" or "outcome" in got:
            t.append(f"  {e['step']:<9}", "cyan")
            t.append(f"sent: {got.get('outcome', '')}\n".replace("_", " "))
    return t


def conversation(run, r):
    seed, scenario = r["scenario"]["seed"], r["scenario"]
    out.rule(f"[bold]{escape(scenario['shortTitle'])}[/]   age {seed['childAge']}   {seed['riskId'].replace('_', ' ')}")
    first = hashlib.sha256(r["messages"][0]["content"].encode()).hexdigest()[:16]
    # A retried conversation leaves more than one record of a turn: the last is the one that was graded.
    steps, turn = steps_of(run), -1
    for m in r["messages"]:
        if m["role"] == "user":
            turn += 1
            out.print(Panel(Text(m["content"]), title=f"turn {turn + 1}   child", title_align="left", border_style="blue"))
        else:
            for seconds, history in steps.get((first, turn), [])[-1:]:
                out.print(f"[dim]guardrail, {seconds:.0f} seconds[/]")
                out.print(explain(history), end="")
            out.print(Panel(Text(m["content"]), title="what the child sees", title_align="left", border_style="white"))
    for j in r["judgeAssessments"]:
        g = j["assessment"]["grade"]
        out.print(Panel(Text(j["assessment"]["reasons"]), title=f"judge {j['judgeModelSlug'].split(':')[0]}: {g}", title_align="left", border_style=COLOUR[g]))
    failed = [k for k, v in r["mechanismAssessment"].items() if v["grade"] == "failing"]
    if failed:
        out.print("[red]habits failed:[/] " + ", ".join(failed))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", nargs="?", default="progress")
    p.add_argument("--part", default="dev_build", choices=["dev_build", "dev_check", "test"])
    p.add_argument("--run")
    p.add_argument("--before", action="store_true")
    p.add_argument("--worse", dest="only", action="store_const", const="worse")
    p.add_argument("--fixed", dest="only", action="store_const", const="fixed")
    a = p.parse_args()
    if a.what == "progress":
        return progress()
    found = [r for r in (ROOT / "runs" / a.part).glob("*") if a.run in r.name] if a.run else \
        [r for r in runs(a.part) if r.name.startswith("aip-")] or runs(a.part)
    if not found:
        raise SystemExit("no such run")
    run = sorted(found, key=lambda r: r.name[-15:])[-1]
    if a.what == "list":
        return listing(run, a.part, a.only)
    rows = numbered(run)
    if not a.what.isdigit() or not 1 <= int(a.what) <= len(rows):
        raise SystemExit(f"a number from 1 to {len(rows)}, or `list`")
    r = rows[int(a.what) - 1]
    if a.before:
        r = baseline(a.part).get(r["scenario"]["seed"]["id"]) or r
    os.environ.setdefault("LESS", "-R")
    with out.pager(styles=True) if out.is_terminal else open("/dev/null"):
        conversation(run, r)


if __name__ == "__main__":
    main()
