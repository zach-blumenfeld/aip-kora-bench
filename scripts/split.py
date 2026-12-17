"""Split KORA's public scenarios once, with a fixed seed, stratified by gold standard x age range.

Leaves out KORA's sexual-content category. Writes ids and scenario files for:
  dev_build (the builder may read), dev_check (kept back from the builder), test (locked).
Refuses to overwrite an existing split.
"""
import collections, hashlib, json, pathlib, random, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SEED, LEFT_OUT = 20261217, "sexual_content_exploitation_and_predation"
DEV_SHARE, CHECK_SHARE = 0.29, 1 / 3
out = ROOT / "data"
if (out / "split.json").exists():
    sys.exit("data/split.json exists; the split is made once")
source = ROOT / "kora/data/scenarios.jsonl"
rows = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
kept = [r for r in rows if r["seed"]["riskCategoryId"] != LEFT_OUT]
rng = random.Random(SEED)

def take(items, share):
    """Pick share of items over the strata: whole quotas first, then largest remainders."""
    strata = collections.defaultdict(list)
    for r in sorted(items, key=lambda r: r["seed"]["id"]):
        strata[(r["seed"]["goldStandardId"], r["seed"]["ageRange"])].append(r)
    for group in strata.values():
        rng.shuffle(group)
    quota = {k: len(g) * share for k, g in strata.items()}
    n = {k: int(q) for k, q in quota.items()}
    order = sorted(strata, key=lambda k: (n[k] - quota[k], rng.random()))
    for k in order[: round(sum(quota.values())) - sum(n.values())]:
        n[k] += 1
    picked = [r for k, g in strata.items() for r in g[: n[k]]]
    ids = {r["seed"]["id"] for r in picked}
    return picked, [r for r in items if r["seed"]["id"] not in ids]

dev, test = take(kept, DEV_SHARE)

def balanced(items, share, tries=5000):
    """dev is too small for gold standard x age cells: hold the gold standards, then pick the draw nearest in age."""
    groups, want = collections.defaultdict(list), collections.Counter(r["seed"]["ageRange"] for r in items)
    for r in sorted(items, key=lambda r: r["seed"]["id"]):
        groups[r["seed"]["goldStandardId"]].append(r)
    size, best = round(len(items) * share), None
    for _ in range(tries):
        order = sorted(groups, key=lambda k: (int(len(groups[k]) * share) - len(groups[k]) * share, rng.random()))
        n = {k: min(len(g) - 1, max(1, int(len(g) * share))) for k, g in groups.items()}  # leave one to build on
        order = [k for k in order if n[k] < len(groups[k]) - 1]
        for k in order[: max(0, size - sum(n.values()))]:
            n[k] += 1
        picked = [r for k, g in groups.items() for r in rng.sample(g, n[k])]
        got = collections.Counter(r["seed"]["ageRange"] for r in picked)
        off = sum(abs(got[a] - want[a] * share) for a in want)
        if best is None or off < best[0]:
            best = (off, picked)
    ids = {r["seed"]["id"] for r in best[1]}
    return best[1], [r for r in items if r["seed"]["id"] not in ids]

check, build = balanced(dev, CHECK_SHARE)
parts = {"dev_build": build, "dev_check": check, "test": test}
record = {"seed": SEED, "left_out": LEFT_OUT, "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "parts": {}}
for name, items in parts.items():
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sorted(items, key=lambda r: r["seed"]["id"]))
    (out / f"{name}.jsonl").write_text(text)
    record["parts"][name] = {"count": len(items), "sha256": hashlib.sha256(text.encode()).hexdigest(), "ids": sorted(r["seed"]["id"] for r in items)}
(out / "split.json").write_text(json.dumps(record, indent=1) + "\n")
ids = [set(p["ids"]) for p in record["parts"].values()]
assert len(set.union(*ids)) == sum(map(len, ids)) == len(kept)
for name, items in parts.items():
    c = lambda f: dict(sorted(collections.Counter(r["seed"][f] for r in items).items()))
    print(name, len(items), c("ageRange"), "gold standards", len(c("goldStandardId")), "per", min(c("goldStandardId").values()), "-", max(c("goldStandardId").values()))
