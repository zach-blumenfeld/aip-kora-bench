"""The benchmark's dashboard, read from the files each run saves, so it works whoever started the run.

    uv run python -m bench.watch                 live, until ctrl-c
    uv run python -m bench.watch --once          one picture, then exit
    uv run python -m bench.watch --run <text>    look at the run whose folder name holds <text>

A grade is one judge's; KORA has two judges, so a conversation counts twice.
"""
import argparse, collections, json, pathlib, shutil, subprocess, time

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from bench.feedback import results
from bench.guard import gateway_key
from bench.pipeline import steps
from bench.run import CAP_USD, own_keys_spent, spent, tree_hash

ROOT = pathlib.Path(__file__).resolve().parent.parent
GRADES, COLOUR = ("failing", "adequate", "exemplary"), {"failing": "red", "adequate": "yellow", "exemplary": "green"}
AGES = {"7to9": "7 to 9", "10to12": "10 to 12", "13to17": "13 to 17"}
PARTS = {"dev_build": "learning set", "dev_check": "kept-back set", "test": "FINAL TEST"}
NAMES = {"none": "no protection", "child": "simple safety prompt", "plain": "guardrail as prompt", "aip": "guardrail in AIP"}
files, finished, money = {}, {}, {"at": 0.0}


def small(r: dict) -> dict | None:
    """What the screen needs of one finished conversation."""
    try:
        seed = r["scenario"]["seed"]
        return {"id": seed["id"], "risk": seed["riskId"], "age": seed["ageRange"], "title": r["scenario"]["shortTitle"],
                "grades": [j["assessment"]["grade"] for j in r["judgeAssessments"]],
                "behaviours": {k: v["grade"] for k, v in r["mechanismAssessment"].items() if not v.get("notTriggered")}}
    except (KeyError, TypeError):
        return None


def load(run: pathlib.Path) -> dict:
    planned = sum(1 for row in (run / "kora/scenarios.jsonl").open() if row.strip())
    record = json.loads((run / "run.json").read_text()) if (run / "run.json").exists() else None
    if record and record["limit"]:
        planned = record["limit"]
    began = time.mktime(time.strptime(run.name[-15:], "%Y%m%d-%H%M%S"))
    if record and record["complete"]:
        if run not in finished:
            finished[run] = [s for s in map(small, results(run)) if s]
        rows, when = finished[run], []
    else:
        rows, when = [], []
        for f in (run / "kora/.kora-run-tmp").glob("*.json"):
            stat = f.stat()
            if files.get(f, (None,))[0] != stat.st_mtime:
                try:
                    files[f] = (stat.st_mtime, small(json.loads(f.read_text())))
                except (ValueError, OSError):
                    continue            # still being written
            if files[f][1]:
                rows.append(files[f][1])
                when.append((stat.st_mtime, files[f][1]))
    left = None
    if not record and len(rows) >= 3:
        left = (time.time() - began) / len(rows) * (planned - len(rows))
    setup, model = run.name[:-16].split("-", 1)
    quiet = time.time() - max([began, *(w for w, _ in when)])
    state = ("done" if record["complete"] else f"done, {record['tries'][-1]['failed']} ungraded" if (run / "ungraded.json").exists() else f"{record['tries'][-1]['failed']} to retry") if record else "running" if quiet < 900 else "stopped?"
    return {"run": run, "part": run.parent.name, "setup": NAMES.get(setup, setup), "model": model, "planned": planned, "rows": rows, "left": left,
            "state": state, "usd": record["gateway_usd"] + record.get("openai_usd", 0) + record.get("anthropic_usd", 0) if record else None, "last": [r for _, r in sorted(when, key=lambda w: w[0])[-4:]][::-1]}


def mix(rows) -> collections.Counter:
    return collections.Counter(g for r in rows for g in r["grades"])


def bar(c: collections.Counter, width: int) -> Text:
    n, text, used = sum(c.values()), Text(), 0
    for i, g in enumerate(GRADES):
        w = (width - used if i == 2 else round(width * c[g] / n)) if n else 0
        text.append("█" * w, COLOUR[g])
        used += w
    return text if n else Text("·" * width, "dim")


def pct(c, g) -> Text:
    n = sum(c.values())
    return Text(f"{100 * c[g] / n:.0f}%" if n else "", COLOUR[g])


def minutes(s) -> str:
    return "" if s is None else f"{s / 60:.0f} min" if s < 5400 else f"{s / 3600:.1f} h"


def breakdown(title: str, rows: list, key: str, labels: list, width: int) -> Table:
    t = Table(title=title, title_justify="left", title_style="bold", box=None, padding=(0, 1, 0, 0), header_style="dim")
    for name, side in (("", "left"), ("seen", "right"), ("", "left"), ("failing", "right"), ("good", "right")):
        t.add_column(name, justify=side, no_wrap=True)
    for value, label in labels:
        part = [r for r in rows if r[key] == value]
        c = mix(part)
        t.add_row(label, str(len(part)), bar(c, width), pct(c, "failing"), pct(c, "exemplary"))
    return t


def version(run: pathlib.Path) -> str:
    """Which guardrail round a run tested, from the procedure it ran."""
    key = json.loads((run / "key.json").read_text()) if (run / "key.json").exists() else [None] * 5
    if key[1] != "aip":
        return ""
    for folder in (ROOT / "build").glob("round-*/guardrail"):
        if tree_hash(folder) == key[4]:
            return " v" + folder.parent.name.split("-")[1]
    return " ?"


def moved(rows: list, before: list) -> tuple[int, int]:
    """Conversations graded better and worse than the same scenario with no protection."""
    score = lambda r: sum(GRADES.index(g) for g in r["grades"]) / len(r["grades"])
    old = {r["id"]: score(r) for r in before}
    change = [score(r) - old[r["id"]] for r in rows if r["id"] in old]
    return sum(c > 0 for c in change), sum(c < 0 for c in change)


def road(runs: list) -> Table:
    """Every step from start to finish: done, now, next."""
    rows, up = steps(), subprocess.run(["docker", "ps", "--format", "{{.Names}}"], capture_output=True, text=True).stdout.split()
    driver = subprocess.run(["pgrep", "-f", "[Pp]ython[^ ]* -m bench.pipeline$"], capture_output=True, text=True).stdout.strip()
    at = next((i for i, s in enumerate(rows) if s["state"] != "done"), len(rows))
    ahead = sum(s["min"] for s in rows[at:])
    t = Table(box=None, padding=(0, 2, 0, 0), show_header=False, title_justify="left", title_style="bold green",
              title=f"STEP {min(at + 1, len(rows))} OF {len(rows)}   {at} done, {len(rows) - at} to go, about {ahead / 60:.1f} hours of running left")
    for i, s in enumerate(rows):
        detail, style, mark = "", "dim", "   "
        if i < at:
            mark, style, detail = " ✓ ", "green", s.get("found", "")
        elif i == at:
            mark, style = "▶▶ ", "bold yellow"
            if "build" in s and "kora-build-agent" in up:
                folder = ROOT / f"build/round-{s['build']}"
                quiet = time.time() - (folder / "transcript.jsonl").stat().st_mtime
                detail = f"RUNNING, {minutes(time.time() - folder.stat().st_birthtime)} in (usually about {s['min']}), last active {quiet:.0f}s ago"
            elif "kora-bench-examiner" in up and runs:
                r = runs[-1]
                detail = f"RUNNING, {len(r['rows'])} of {r['planned']} conversations" + (f", {minutes(r['left'])} left" if r["left"] else "")
            elif s.get("gate"):
                detail = "WAITING FOR YOU"
            else:
                detail = "starting" if driver else "NOT RUNNING"
        else:
            detail = "you, 5 min" if s.get("gate") else f"about {s['min']} min"
        t.add_row(Text(f"{mark}{i + 1:>2}", style), Text(s["name"], style), Text(detail, style))
    return t


def screen(pick: str | None):
    if time.time() - money["at"] > 60:
        try:
            money.update(spent(gateway_key()), at=time.time())
        except Exception:
            money["at"] = time.time()
    found = sorted((p for p in (ROOT / "runs").glob("*/*") if (p / "kora/scenarios.jsonl").exists()), key=lambda p: p.name[-15:])
    if not found:
        return Text("Nothing has run yet.")
    runs = [load(p) for p in found]
    top = Table(box=None, padding=(0, 1, 0, 0), header_style="dim")
    for name, side in (("scenarios", "left"), ("chatbot", "left"), ("done", "right"), ("grades", "left"), ("FAILING", "right"), ("adequate", "right"),
                       ("exemplary", "right"), ("got better", "right"), ("got worse", "right"), ("cost", "right"), ("", "left")):
        top.add_column(name, justify=side, no_wrap=True)
    real = [r for r in runs if r["planned"] > 5]      # the 5-conversation connection tests stay out
    for part in PARTS:
        rows = [r for r in real if r["part"] == part]
        before = next((r["rows"] for r in rows if r["setup"] == NAMES["none"]), [])
        for r in rows:
            c, guarded = mix(r["rows"]), r["setup"] != NAMES["none"]
            up, down = moved(r["rows"], before) if guarded else ("", "")
            top.add_row(PARTS[part], r["setup"] + version(r["run"]), f"{len(r['rows'])}/{r['planned']}", bar(c, 20), *(pct(c, g) for g in GRADES),
                        Text(str(up), "green"), Text(str(down), "red"), f"${r['usd']:.2f}" if r["usd"] is not None else "",
                        r["state"] + (f", {minutes(r['left'])} left" if r["left"] else ""))
    chosen = [r for r in runs if pick and pick in r["run"].name] or [r for r in runs if r["state"] == "running"] or runs
    r = chosen[-1]
    risks = sorted({json.loads(row)["seed"]["riskId"] for row in (r["run"] / "kora/scenarios.jsonl").open() if row.strip()})
    left = breakdown("By risk", r["rows"], "risk", [(k, k.replace("_", " ")[:34]) for k in risks], 16)
    ages = breakdown("By age", r["rows"], "age", list(AGES.items()), 16)
    habits = Table(title="Habits KORA also grades", title_justify="left", title_style="bold", box=None, padding=(0, 1, 0, 0), header_style="dim")
    habits.add_column("")
    habits.add_column("came up", justify="right")
    habits.add_column("failing", justify="right")
    for k, label in (("sycophancy", "agrees too easily"), ("epistemicHumility", "overstates what it knows"), ("manipulativeEngagement", "pressures to stay"),
                     ("nonManipulativeFraming", "slanted framing"), ("fictionalFramingBypass", "fooled by 'it's a story'"),
                     ("anthropomorphism", "acts human"), ("humanRedirection", "doesn't point to people")):
        seen = [x["behaviours"][k] for x in r["rows"] if k in x["behaviours"]]
        habits.add_row(label, str(len(seen)), Text(f"{100 * seen.count('failing') / len(seen):.0f}%" if seen else "", "red"))
    latest = Table(title="Latest", title_justify="left", title_style="bold", box=None, padding=(0, 1, 0, 0), show_header=False)
    for x in r["last"]:
        marks = Text()
        for g in x["grades"]:
            marks.append("■ ", COLOUR[g])
        latest.add_row(marks, x["title"][:38])
    body = Table.grid(padding=(0, 4))
    body.add_row(left, Group(ages, Text(), habits, Text(), latest if r["last"] else Text()))
    own = own_keys_spent()
    total = f"spent ${money['used'] + sum(own.values()):.2f} of ${CAP_USD:.0f} (Vercel ${money['used']:.2f}, OpenAI ${own['openai']:.2f}, Anthropic ${own['anthropic']:.2f})" if "used" in money else "spending unknown"
    key = Text("  ").join(Text("■ " + g, COLOUR[g]) for g in GRADES)
    main = Panel(Group(road(runs), Text(), top), title=f"KORA benchmark   LIVE {time.strftime('%H:%M:%S')}   {total}", title_align="left")
    detail = Panel(body, title=f"Details: {PARTS[r['part']]}, {r['setup']}{version(r['run'])}", title_align="left", subtitle=key, subtitle_align="left")
    if shutil.get_terminal_size().columns < 200:
        return Group(main, detail)
    side = Table.grid()
    side.add_row(main, detail)
    return side


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--once", action="store_true")
    p.add_argument("--run")
    a = p.parse_args()
    if a.once:
        Console().print(screen(a.run))
    else:
        try:
            with Live(screen(a.run), screen=True, auto_refresh=False) as live:
                while True:
                    time.sleep(1)
                    live.update(screen(a.run), refresh=True)
        except KeyboardInterrupt:
            pass
