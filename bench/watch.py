"""The benchmark's progress on one screen.

    uv run python -m bench.watch          once
    uv run python -m bench.watch --live   redrawn every 10 seconds, until ctrl-c
"""
import collections, json, pathlib, sys, time

from bench.guard import gateway_key
from bench.run import CAP_USD, spent

ROOT = pathlib.Path(__file__).resolve().parent.parent


def grades(files) -> collections.Counter:
    seen = collections.Counter()
    for f in files:
        try:
            r = json.loads(f.read_text())
            seen.update(j["assessment"]["grade"] for j in r.get("judgeAssessments", []))
        except (ValueError, OSError, AttributeError, KeyError, TypeError):
            pass                        # a file still being written
    return seen


def final(run: pathlib.Path) -> collections.Counter:
    seen = collections.Counter()
    for score in json.loads((run / "kora/results.json").read_text())["scores"]:
        seen.update(dict(zip(("failing", "adequate", "exemplary"), score["sums"]["as"])))
    return seen


def line(run: pathlib.Path) -> str:
    part = json.loads((run / "run.json").read_text()) if (run / "run.json").exists() else None
    planned = sum(1 for _ in (run / "kora/scenarios.jsonl").open())
    tmp = [f for f in (run / "kora/.kora-run-tmp").rglob("*.json") if not f.name.startswith("stamp")]
    if part:
        planned, done = part["limit"] or planned, part["tries"][-1]["completed"]
        state = "done" if part["complete"] else f"{part['tries'][-1]['failed']} to retry"
        cost, g = f"${part['gateway_usd']:.2f}", final(run) if part["complete"] else grades(tmp)
    else:
        done, g, state, cost = len(tmp), grades(tmp), "running", "..."
    n = sum(g.values())
    mix = "  ".join(f"{k} {100 * g[k] / n:3.0f}%" for k in ("failing", "adequate", "exemplary")) if n else "no grades yet"
    bar = "#" * round(20 * done / planned) + "." * (20 - round(20 * done / planned))
    return f"{run.parent.name:<10} {run.name[:-16]:<24} [{bar}] {done:>3}/{planned:<3} {mix:<48} {cost:>7}  {state}"


def show():
    money = spent(gateway_key())
    print(f"KORA benchmark   {time.strftime('%H:%M:%S')}   spent ${money['used']:.2f} of ${CAP_USD:.0f}   (grades are per judge, two judges a conversation)\n")
    runs = sorted((p for p in (ROOT / "runs").glob("*/*") if (p / "kora/scenarios.jsonl").exists()), key=lambda p: p.name[-15:])
    print("\n".join(line(r) for r in runs) or "nothing has run yet")


if __name__ == "__main__":
    while True:
        if "--live" in sys.argv:
            print("\033[2J\033[H", end="")
        show()
        if "--live" not in sys.argv:
            break
        time.sleep(10)
