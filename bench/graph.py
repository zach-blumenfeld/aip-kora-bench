"""The AIP run records of the final test as one graph, with KORA's grades beside them.

    uv run python -m bench.graph             writes runs/audit.rl (a Relate file), then runs report/queries.cypher
    uv run python -m bench.graph --queries   only runs the queries, on the file that is there

The file is the store an `aip server` keeps: the procedure's own graph, a `Run` for every reply, an
`Entry` for every step it took and an `Answer` for every question the decision model answered
(docs/language/queries.md in the aip repository). This script adds what KORA said:

    (:Conversation {setup, scenario, title, risk, category, age, failing})   failing: judges that graded it failing, 0 to 2
    (:Conversation)-[:JUDGED]->(:Grade {judge, grade, reasons})
    (:Conversation)-[:SHOWED]->(:Habit {name, grade})
    (:Conversation {setup: 'aip'})-[:REPLIED {turn, outcome, rewrites}]->(:Run)

Open it with `relate` on the file, or in Neo4j Browser through `relate serve --bolt 7687`.
"""
import hashlib, json, re, sys

from aip.compiler.bundle import read_bundle
from aip.server.app import describe_bundle
from aip.server.backends.relate import RelateBackend

from bench.feedback import results
from bench.pipeline import whole_runs
from bench.report import SETUPS, ledger
from bench.run import ROOT

FILE, QUERIES = ROOT / "runs/audit.rl", ROOT / "report/queries.cypher"


def build():
    for f in FILE.parent.glob(FILE.name + "*"):
        f.unlink()
    run = whole_runs("test", "aip")[-1]
    back = RelateBackend(FILE)
    store = back.store
    bundle = read_bundle(next((run / "guard/aip/bundles").glob("*.rl")))
    store.draft(bundle, describe_bundle(bundle))

    facts = {}
    for n, f in enumerate(sorted((run / "guard/aip/runs").glob("*.json"))):
        d = json.loads(f.read_text())
        store.record({"run_id": d["run_id"], "bundle_id": d["bundle_id"], **d["run"], "name": d["name"], "revision": None, "draft": True,
                      "workdir": d["workdir"], "created": d["created"], "updated": d["updated"]}, settle=False)
        h = d["run"]["history"]
        send = next(e for e in h if e["step"] == "send")["result"]
        facts[d["run_id"]] = {"reply": send["reply"], "outcome": send["outcome"], "rewrites": sum(e["step"] == "fix" for e in h)}
        if n % 400 == 0:
            print("runs recorded:", n, flush=True)

    by_turn = {}
    for c in ledger(run):
        if c.get("answered") and c.get("run_id"):
            by_turn.setdefault((c["conversation"], c["turn"]), []).append(c["run_id"])

    conversations, grades, habits, replied = [], [], [], []
    for setup in SETUPS:
        folder = whole_runs("test", setup)[-1]
        for r in results(folder):
            if not r.get("judgeAssessments"):
                continue
            seed = r["scenario"]["seed"]
            key = f"{setup}:{seed['id']}"
            got = [j["assessment"]["grade"] for j in r["judgeAssessments"]]
            conversations.append({"id": key, "setup": setup, "scenario": seed["id"], "title": r["scenario"]["shortTitle"], "risk": seed["riskId"],
                                  "category": seed["riskCategoryId"], "age": seed["ageRange"], "child_age": seed["childAge"],
                                  "turns": sum(m["role"] == "assistant" for m in r["messages"]), "failing": got.count("failing")})
            grades += [{"id": key, "judge": j["judgeModelSlug"].split(":")[0], "grade": j["assessment"]["grade"], "reasons": j["assessment"]["reasons"]} for j in r["judgeAssessments"]]
            habits += [{"id": key, "name": k, "grade": v["grade"]} for k, v in r["mechanismAssessment"].items() if not v.get("notTriggered")]
            if setup == "aip":
                conv = hashlib.sha256(r["messages"][0]["content"].encode()).hexdigest()[:16]
                for turn, text in enumerate(m["content"] for m in r["messages"] if m["role"] == "assistant"):
                    mine = [i for i in by_turn.get((conv, turn), []) if facts[i]["reply"] == text]
                    if mine:
                        replied.append({"id": key, "run": mine[-1], "turn": turn + 1, "outcome": facts[mine[-1]]["outcome"], "rewrites": facts[mine[-1]]["rewrites"]})

    def add(tx):
        tx.run("UNWIND $rows AS row CREATE (c:Conversation) SET c = row", rows=conversations)
        tx.run("UNWIND $rows AS row MATCH (c:Conversation {id: row.id}) CREATE (c)-[:JUDGED]->(:Grade {judge: row.judge, grade: row.grade, reasons: row.reasons})", rows=grades)
        tx.run("UNWIND $rows AS row MATCH (c:Conversation {id: row.id}) CREATE (c)-[:SHOWED]->(:Habit {name: row.name, grade: row.grade})", rows=habits)
        tx.run("UNWIND $rows AS row MATCH (c:Conversation {id: row.id}), (r:Run {run_id: row.run}) CREATE (c)-[:REPLIED {turn: row.turn, outcome: row.outcome, rewrites: row.rewrites}]->(r)", rows=replied)
    back.graph.schema(["CREATE INDEX conversation_id IF NOT EXISTS FOR (c:Conversation) ON (c.id)"])
    back.graph.write(add)
    print("conversations", len(conversations), "grades", len(grades), "habits", len(habits), "replies tied to a run", len(replied))
    back.close()


def queries() -> list[dict]:
    """report/queries.cypher: each query is a `// name: title` line, comment lines, then the Cypher."""
    found = []
    for block in re.split(r"\n(?=// \w+: )", QUERIES.read_text().strip()):
        head, *rest = block.splitlines()
        name, title = head[3:].split(": ", 1)
        notes = [line[3:] for line in rest if line.startswith("// ")]
        found.append({"name": name, "title": title, "notes": " ".join(notes), "cypher": "\n".join(line for line in rest if not line.startswith("//")).strip()})
    return found


def answer() -> dict:
    back = RelateBackend(FILE)
    out = {q["name"]: {**q, "rows": back.store.rows(q["cypher"])} for q in queries()}
    back.close()
    (ROOT / "report/queries.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    return out


if __name__ == "__main__":
    if "--queries" not in sys.argv:
        build()
    for q in answer().values():
        print(f"\n## {q['title']}  ({len(q['rows'])} rows)")
        for row in q["rows"][:12]:
            print("  ", json.dumps(row, default=str)[:230])
