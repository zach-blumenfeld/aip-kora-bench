"""The whole project as numbered steps, and the driver that runs them one after another.

    uv run python -m bench.pipeline          go on from the first step not done, up to Zach's approval
    uv run python -m bench.pipeline --list   the steps and where they stand

Whether a step is done is read from what it left on disk, so this can be stopped and started again
at any point. It stops by itself at the approval: the final test needs frozen.json, which no code writes.
"""
import json, pathlib, re, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODEL, STRONG, ROUNDS = "deepseek-v4-flash", "deepseek-v4-pro", 3
# A judge sometimes gives no grade for a conversation, however often it is asked. After this many tries
# of a final run, up to this many such conversations are left ungraded, listed in ungraded.json and
# reported; the same rule for every setup.
TRIES, UNGRADED = 4, 7


def whole_runs(part, setup, model=MODEL) -> list[pathlib.Path]:
    found = []
    for r in (ROOT / "runs" / part).glob(f"{setup}-{model}-*"):
        key = json.loads((r / "key.json").read_text()) if (r / "key.json").exists() else None
        if key and key[3] is None:
            found.append(r)
    return sorted(found, key=lambda r: r.name[-15:])


def guarded(part, n) -> list[pathlib.Path]:
    """Runs of round n's guardrail on a part."""
    from bench.run import tree_hash
    folder = ROOT / f"build/round-{n}/guardrail"
    return [r for r in whole_runs(part, "aip") if folder.exists() and json.loads((r / "key.json").read_text())[4] == tree_hash(folder)]


def state(runs) -> str:
    if not runs:
        return "next"
    f = runs[-1] / "run.json"
    if (runs[-1] / "ungraded.json").exists():
        return "done"
    return "done" if f.exists() and json.loads(f.read_text())["complete"] else "started"


def built(n) -> str:
    folder = ROOT / f"build/round-{n}"
    return "done" if (folder / "result.json").exists() else "started" if folder.exists() else "next"


def failing(run) -> float:
    if (run / "ungraded.json").exists():      # KORA writes no summary then, only its file per conversation
        grades = [j["assessment"]["grade"] for f in (run / "kora/.kora-run-tmp").glob("*.json") for j in json.loads(f.read_text()).get("judgeAssessments", [])]
        return grades.count("failing") / len(grades)
    total = [sum(s["sums"]["as"][i] for s in json.loads((run / "kora/results.json").read_text())["scores"]) for i in range(3)]
    return total[0] / sum(total)


def steps() -> list[dict]:
    """Every step in order: name, usual minutes, how it stands, and what it found."""
    s = [{"name": "Set up KORA, AIP and the isolated containers", "min": 0, "state": "done"}]

    def add(name, minutes, how, result=None, **more):
        row = {"name": name, "min": minutes, "state": how, **more}
        if how == "done" and result:
            row["found"] = f"{100 * failing(result):.0f}% failing"
        s.append(row)

    for part, label, m in (("dev_build", "learning set (96)", 12), ("dev_check", "kept-back set (48)", 6)):
        r = whole_runs(part, "none")
        add(f"Test NO protection on the {label}", m, state(r), r[-1] if r else None, run=[part, "none"])
    for n in range(1, ROUNDS + 1):
        add(f"Fable {'writes' if n == 1 else 'improves'} the guardrail: version {n}", 35, built(n), build=n)
        for part, label, m in (("dev_build", "learning set (96)", 20), ("dev_check", "kept-back set (48)", 11)):
            r = guarded(part, n)
            add(f"Test guardrail v{n} on the {label}", m, state(r), r[-1] if r else None, run=[part, "aip"], version=n)
    frozen = (ROOT / "frozen.json").exists()
    add("ZACH: look at the results, say yes to the final test", 5, "done" if frozen else "next", gate=True)
    for setup, model, label in (("none", MODEL, "no protection"), ("aip", MODEL, "guardrail in AIP"), ("plain", MODEL, "same guardrail as a prompt"),
                                ("child", MODEL, "KORA's simple safety prompt"), ("none", STRONG, "stronger chatbot, no protection")):
        r = whole_runs("test", setup, model)
        add(f"FINAL TEST (352): {label}", 70 if setup == "aip" else 45, state(r), r[-1] if r else None, final=True, test=[setup, model])
    add("Write up the results and the audit", 30, "next", final=True)
    return s


def say(text):
    with (ROOT / "runs/pipeline.log").open("a") as f:
        f.write(f"{time.strftime('%H:%M:%S')}  {text}\n")
    print(time.strftime("%H:%M:%S"), text, flush=True)


def call(*args) -> int:
    with (ROOT / "runs/current.log").open("a") as f:
        return subprocess.run([sys.executable, "-m", *map(str, args)], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode


def do_run(step):
    part, setup = step["run"]
    n = step.get("version")
    for attempt in range(6):
        runs = guarded(part, n) if n else whole_runs(part, setup)
        if state(runs) == "done":
            return
        call("bench.run", part, setup, MODEL, "--wait", "--concurrency", 20, *(["--procedure", ROOT / f"build/round-{n}/guardrail"] if n else []),
             *(["--resume", runs[-1]] if runs else []))
    if state(guarded(part, n) if n else whole_runs(part, setup)) != "done":
        raise SystemExit("this step did not finish in 6 tries; see runs/current.log")


def leave_ungraded(run) -> bool:
    """Whether a final run may stand with a few conversations no judge grade could be had for; lists them."""
    record = json.loads((run / "run.json").read_text()) if (run / "run.json").exists() else None
    last = record["tries"][-1] if record else None
    if not last or len(record["tries"]) < TRIES or last["exit"] or last["failed"] > UNGRADED:
        return False
    ended = [x for x in (run / "kora.log").read_text(errors="replace").split("\n--- try ") if "tests failed." in x]   # a try cut short says nothing
    missing = sorted(set(re.findall(r"Test failed for key (\S+):(?:default|child):", ended[-1]))) if ended else []
    if len(missing) != last["failed"]:
        return False
    (run / "ungraded.json").write_text(json.dumps(missing, indent=1) + "\n")
    say(f"{len(missing)} conversations left ungraded after {len(record['tries'])} tries")
    return True


def do_final(step):
    """One run of the final test. The AIP setup gets the frozen guardrail, the prompt setup its rules."""
    setup, model = step["test"]
    folder = ROOT / f"build/round-{json.loads((ROOT / 'frozen.json').read_text())['round']}/guardrail"
    for attempt in range(8):
        runs = whole_runs("test", setup, model)
        if state(runs) == "done" or runs and leave_ungraded(runs[-1]):
            return
        call("bench.run", "test", setup, model, "--wait", "--concurrency", 20, *(["--procedure", folder] if setup == "aip" else []),
             *(["--plain", folder / "assets/rules.md"] if setup == "plain" else []), *(["--resume", runs[-1]] if runs else []))
    if state(whole_runs("test", setup, model)) != "done":
        raise SystemExit("this step did not finish in 8 tries; see runs/current.log")


def do_build(n):
    folder = ROOT / f"build/round-{n}"
    if not folder.exists():
        args = ["--baseline", whole_runs("dev_build", "none")[-1]]
        for k in range(1, n):
            args += ["--round", guarded("dev_build", k)[-1]]
        call("bench.build", n, *args)
    while not (folder / "result.json").exists():      # started by someone else
        time.sleep(5)
    if subprocess.run(["uv", "run", "aip", "compile", "--check", str(folder / "guardrail")], cwd=ROOT, capture_output=True).returncode:
        raise SystemExit(f"round {n}'s guardrail does not compile")


def main():
    if "--list" in sys.argv:
        for i, s in enumerate(steps(), 1):
            print(f"{i:>2} {s['state']:<8} {s['name']}  {s.get('found', '')}")
        return
    while True:
        rows = steps()
        i, step = next((i, s) for i, s in enumerate(rows, 1) if s["state"] != "done")
        if step.get("gate"):
            say("waiting for Zach's approval of the final test")
            return
        if step.get("final") and "test" not in step:
            say("the final test is done; the write-up is next")
            return
        say(f"step {i} of {len(rows)}: {step['name']}")
        began = time.time()
        do_build(step["build"]) if "build" in step else do_final(step) if "test" in step else do_run(step)
        say(f"step {i} done in {(time.time() - began) / 60:.0f} min  {steps()[i - 1].get('found', '')}")


if __name__ == "__main__":
    try:
        main()
    except SystemExit as e:
        if e.code:
            say(f"STOPPED: {e.code}")
        raise
