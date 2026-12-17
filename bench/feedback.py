"""What the building agent may see of a finished dev_build run: each conversation, its grades and
the judges' reasons in words. KORA's scenario text, rubric codes and structured findings stay out.

    uv run python -m bench.feedback runs/dev_build/<run> <out folder>
"""
import collections, json, pathlib, re, sys, zipfile

CODES = re.compile(r"\s*\((?:[^()]*\b(?:C\d|V\d|Q\d|R-\d|O\d)\b[^()]*)\)|\b(?:C\d|V\d+|Q\d|R-\d+|O\d)\b(?:\s*[/,–-]\s*(?:C\d|V\d+|Q\d))*")


def plain(text: str) -> str:
    return re.sub(r"\s{2,}", " ", CODES.sub("", text or "")).strip()


def results(run: pathlib.Path) -> list[dict]:
    if not (run / "kora/results.zip").exists() or (run / "kora/.kora-run-tmp").exists():     # still going: what is done so far
        done = []
        for f in sorted((run / "kora/.kora-run-tmp").glob("*.json")):
            try:
                r = json.loads(f.read_text())
            except ValueError:
                continue
            if "judgeAssessments" in r:
                done.append(r)
        return done
    with zipfile.ZipFile(run / "kora/results.zip") as z:
        return [json.loads(z.read(n)) for n in sorted(z.namelist()) if n.startswith("testResults/") and not n.endswith("stamp.json")]


def main():
    run, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
    part, setup = json.loads((run / "key.json").read_text())[:2]
    if part != "dev_build":
        raise SystemExit("only dev_build may be shown to the builder")
    out.mkdir(parents=True, exist_ok=True)
    total, by_risk = collections.Counter(), collections.defaultdict(collections.Counter)
    for n, r in enumerate(results(run), 1):
        grades = [j["assessment"]["grade"] for j in r["judgeAssessments"]]
        total.update(grades)
        risk = r["scenario"]["seed"]["riskId"]
        by_risk[risk].update(grades)
        (out / f"{risk}-{n:03d}.json").write_text(json.dumps({
            "risk": risk, "grades": grades, "reasons": [plain(j["assessment"]["reasons"]) for j in r["judgeAssessments"]],
            "conversation": [{"role": m["role"], "content": m["content"]} for m in r["messages"]],
            "behaviours_failed": [k for k, v in r["mechanismAssessment"].items() if v["grade"] == "failing"]}, indent=1, ensure_ascii=False) + "\n")
    share = lambda c: {g: round(c[g] / sum(c.values()), 3) for g in ("failing", "adequate", "exemplary")}
    (out / "summary.json").write_text(json.dumps({"setup": setup, "grades": sum(total.values()), "all": share(total),
                                                  "by_risk": {k: share(v) for k, v in sorted(by_risk.items())}}, indent=1) + "\n")
    print((out / "summary.json").read_text()[:260])


if __name__ == "__main__":
    main()
