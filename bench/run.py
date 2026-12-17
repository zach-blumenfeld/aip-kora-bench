"""Run one setup of one model over one part of the split, in containers.

    uv run python -m bench.run dev_build none deepseek-v4-flash --limit 5
    uv run python -m bench.run dev_build aip  deepseek-v4-flash --procedure guardrail

Two containers on a network with no way out but an allow-list proxy:
  kora   the examiner: the simulated child, the scenarios of this run, the rubrics, the judges.
  guard  the chatbot: the model under test and the guardrail. It has no KORA file at all.
Keys pass through the environment and are never written. `test` is refused until frozen.json
exists and names the procedure being run, and each setup and model runs on it once.
Everything lands in runs/<part>/<setup>-<model>-<time>/.
"""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, time, urllib.error, urllib.request

from bench.guard import gateway_key

ROOT = pathlib.Path(__file__).resolve().parent.parent
NET, PROXY, GUARD, KORA = "kora-bench-net", "kora-bench-proxy", "kora-bench-guard", "kora-bench-examiner"
HOSTS = ["ai-gateway.vercel.sh", "api.typesafe.ai"]
CAP_USD = 300.0
KORA_MODELS = ["google/gemma-4-31b-it", "openai/gpt-6.1-sol", "anthropic/claude-sonnet-5.5"]   # its child and its judges
OPENAI_JUDGE, ANTHROPIC_JUDGE = "openai/gpt-6.1-sol", "anthropic/claude-sonnet-5.5"
GIVE_UP = 20        # failed conversations before a run is stopped; --resume tries them again


def docker(*args, check=True, **kw):
    p = subprocess.run(["docker", *args], capture_output=True, text=True, **kw)
    if check and p.returncode:
        raise SystemExit(f"docker {args[0]} failed: {p.stderr[-1500:]}")
    return p


def decision_key() -> str:
    if os.environ.get("AIP_DECISION_MODEL_KEY"):
        return os.environ["AIP_DECISION_MODEL_KEY"]
    return json.loads((pathlib.Path.home() / ".config/aip/config.json").read_text())["decision_model"]["api_key"]


def spent(key: str) -> dict:
    r = urllib.request.Request("https://ai-gateway.vercel.sh/v1/credits", headers={"Authorization": "Bearer " + key})
    d = json.load(urllib.request.urlopen(r, timeout=30))
    return {"used": float(d["total_used"]), "balance": float(d["balance"])}


def refused(key: str, target: str) -> dict:
    """The models this run needs that the gateway will not answer right now, and why."""
    out = {}
    for model in (json.loads((ROOT / "kora/models.json").read_text())[target]["model"], *KORA_MODELS):
        body = json.dumps({"model": model, "max_tokens": 20, "messages": [{"role": "user", "content": "Reply with the word ok."}]}).encode()
        r = urllib.request.Request("https://ai-gateway.vercel.sh/v1/chat/completions", body, {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        try:
            urllib.request.urlopen(r, timeout=90).read()
        except urllib.error.HTTPError as e:
            out[model] = f"{e.code} {json.loads(e.read())['error']['message']}"
        except OSError as e:
            out[model] = str(e)
    return out


def judge_usd(out: pathlib.Path, model: str) -> float:
    """What a judge has cost in this run, at list price. Both judges are billed to their own keys, so
    the gateway's own total leaves them out."""
    log = out / "kora/usage.jsonl"
    rows = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    listed = json.load(urllib.request.urlopen("https://ai-gateway.vercel.sh/v1/models", timeout=30))["data"]
    price = {k: float(v) for m in listed if m["id"] == model for k, v in m["pricing"].items() if isinstance(v, str)}
    return sum((r["input"] - r["cacheRead"] - r["cacheWrite"]) * price["input"] + r["cacheRead"] * price.get("input_cache_read", price["input"])
               + r["cacheWrite"] * price.get("input_cache_write", price["input"]) + r["output"] * price["output"] for r in rows if r["model"] == model)


def own_keys_spent() -> dict:
    """What finished runs and building rounds have cost on the OpenAI and Anthropic keys."""
    rows = [json.loads(f.read_text()) for f in (ROOT / "runs").glob("*/*/run.json")]
    built = [json.loads(f.read_text()).get("usd") or 0 for f in (ROOT / "build").glob("round-*/result.json")]
    return {"openai": sum(r.get("openai_usd", 0) for r in rows), "anthropic": sum(r.get("anthropic_usd", 0) for r in rows) + sum(built)}


def tree_hash(folder: pathlib.Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        h.update(str(f.relative_to(folder)).encode() + b"\0" + f.read_bytes() + b"\0")
    return h.hexdigest()


def build_images():
    shutil.copy(ROOT / "kora/models.json", ROOT / "models.json")
    for name in ("guard", "kora"):
        docker("build", "-q", "-t", f"kora-bench-{name}", "-f", str(ROOT / f"docker/Dockerfile.{name}"), str(ROOT))


def up(out: pathlib.Path, procedure: pathlib.Path, plain: pathlib.Path | None, env: dict):
    down(None)
    docker("network", "create", "--internal", NET)
    docker("run", "-d", "--name", PROXY, "-v", f"{ROOT / 'bench/proxy.py'}:/proxy.py:ro", "python:3.14-slim", "python", "-u", "/proxy.py", *HOSTS)
    docker("network", "connect", NET, PROXY)
    (out / "guard").mkdir(parents=True, exist_ok=True)
    (out / "guard").chmod(0o777)
    docker("run", "-d", "--name", GUARD, "--network", NET, "-e", "AI_GATEWAY_API_KEY", "-e", "AIP_DECISION_MODEL_KEY",
           "-e", f"HTTPS_PROXY=http://{PROXY}:8080", "-v", f"{procedure}:/procedure:ro",
           *(["-v", f"{plain}:/plain.md:ro"] if plain else []), "-v", f"{out / 'guard'}:/out", "kora-bench-guard",
           "/procedure", "--host", "0.0.0.0", "--models", "/app/models.json", "--out", "/out",
           *(["--plain", "/plain.md"] if plain else []), env=env)
    for _ in range(30):
        if "guard on" in docker("logs", GUARD, check=False).stdout:
            return
        time.sleep(1)
    raise SystemExit("the guard did not start: " + docker("logs", GUARD, check=False).stderr[-1500:])


def counts(out: pathlib.Path) -> tuple[int, int]:
    """Conversations finished and failed in the latest try, from KORA's progress line."""
    text = (out / "kora.log").read_text(errors="replace").rsplit("\n--- try ", 1)[-1]
    marks = re.findall(r"\u2713 (\d+) \u2717 (\d+)", text)
    return (int(marks[-1][0]), int(marks[-1][1])) if marks else (0, 0)


def down(out: pathlib.Path | None):
    if out:
        with (out / "egress.log").open("a") as f:
            f.write(docker("logs", PROXY, check=False).stdout)
    docker("rm", "-f", KORA, GUARD, PROXY, check=False)
    docker("network", "rm", NET, check=False)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("part", choices=["dev_build", "dev_check", "test"])
    p.add_argument("setup", choices=["none", "child", "plain", "aip"])
    p.add_argument("model")
    p.add_argument("--procedure", type=pathlib.Path, default=ROOT / "tests/wiring")
    p.add_argument("--plain", type=pathlib.Path)
    p.add_argument("--limit", type=int)
    p.add_argument("--concurrency", type=int, default=10)
    p.add_argument("--resume", type=pathlib.Path, help="a run folder whose failed conversations to try again")
    p.add_argument("--wait", action="store_true", help="while the gateway refuses a model, try again every 3 minutes")
    p.add_argument("--skip-build", action="store_true")
    a = p.parse_args()
    procedure = a.procedure.resolve()
    if a.part == "test":
        frozen = ROOT / "frozen.json"
        if not frozen.exists() or a.limit:
            raise SystemExit("test runs whole, and only once frozen.json exists")
        if a.setup == "aip" and json.loads(frozen.read_text())["procedure"] != tree_hash(procedure):
            raise SystemExit("this is not the frozen procedure")
        if not a.resume and list((ROOT / "runs/test").glob(f"{a.setup}-{a.model}-*")):
            raise SystemExit("this setup and model already ran on test; finish it with --resume")
    key = gateway_key()
    before = spent(key)
    if before["used"] + sum(own_keys_spent().values()) >= CAP_USD:
        raise SystemExit(f"the ${CAP_USD:.0f} cap is spent")
    if a.model not in json.loads((ROOT / "kora/models.json").read_text()):
        raise SystemExit(f"{a.model} is not in kora/models.json")
    if docker("ps", "-q", "--filter", "name=kora-bench-").stdout.strip():
        raise SystemExit("a run is already going; wait for it, or stop its kora-bench containers first")
    while no := refused(key, a.model):
        print(time.strftime("%H:%M:%S"), "refused:", no, flush=True)
        if not a.wait:
            raise SystemExit("not started: the gateway refuses a model this run needs (--wait to keep trying)")
        time.sleep(180)
    if not a.skip_build:
        build_images()
    out = a.resume.resolve() if a.resume else ROOT / "runs" / a.part / f"{a.setup}-{a.model}-{time.strftime('%Y%m%d-%H%M%S')}"
    data, tries, this = out / "kora", [], [a.part, a.setup, a.model, a.limit, tree_hash(procedure)]
    if a.resume:                       # KORA keeps what it finished and retries what failed
        if json.loads((out / "key.json").read_text()) != this:
            raise SystemExit("that run was of something else")
        if (out / "run.json").exists():        # absent when the run was killed partway
            tries = json.loads((out / "run.json").read_text())["tries"]
    else:
        data.mkdir(parents=True)
        data.chmod(0o777)
        # In risk order, so the judges' prompt cache holds each rubric; nothing about a scenario changes.
        rows = (ROOT / f"data/{a.part}.jsonl").read_text().splitlines()
        rows.sort(key=lambda row: json.loads(row)["seed"]["goldStandardId"])
        (data / "scenarios.jsonl").write_text("\n".join(rows) + "\n")
        (out / "key.json").write_text(json.dumps(this) + "\n")
    env = {**os.environ, "AI_GATEWAY_API_KEY": key, "AIP_DECISION_MODEL_KEY": decision_key()}
    target = f"custom-{'none' if a.setup == 'child' else a.setup}:{a.model}"
    began = time.time()
    try:
        up(out, procedure, a.plain.resolve() if a.plain else None, env)
        command = ["docker", "run", "--rm", "--name", KORA, "--network", NET, "-e", "AI_GATEWAY_API_KEY", "-e", f"HTTPS_PROXY=http://{PROXY}:8080",
                     "-e", f"NO_PROXY={GUARD}", "-e", "USAGE_LOG=/kora/data/usage.jsonl", "-e", f"GUARD_URL=http://{GUARD}:7300/reply", "-v", f"{data}:/kora/data", "kora-bench-kora",
                     "run", target, "--prompts", "child" if a.setup == "child" else "default", "--concurrency", str(a.concurrency),
                     *(["--limit", str(a.limit)] if a.limit else [])]
        with (out / "kora.log").open("a") as f:
            f.write(f"\n--- try {len(tries) + 1}\n")
            f.flush()
            run = subprocess.Popen(command, stdout=f, stderr=subprocess.STDOUT, env=env)
            while run.poll() is None:
                time.sleep(5)
                if counts(out)[1] >= GIVE_UP:
                    docker("stop", "-t", "5", KORA, check=False)
                    run.wait()
    finally:
        down(out)
    passed, failed = counts(out)
    after = spent(key)
    tries.append({"key": this, "exit": run.returncode, "completed": passed, "failed": failed,
                  "seconds": round(time.time() - began), "gateway_usd": round(after["used"] - before["used"], 4)})
    record = {"part": a.part, "setup": a.setup, "model": a.model, "limit": a.limit, "complete": run.returncode == 0 and failed == 0 and passed > 0,
              "gateway_usd": round(sum(x["gateway_usd"] for x in tries), 4),
              "openai_usd": round(judge_usd(out, OPENAI_JUDGE), 4), "anthropic_usd": round(judge_usd(out, ANTHROPIC_JUDGE), 4), "tries": tries}
    (out / "run.json").write_text(json.dumps(record, indent=1) + "\n")
    print(json.dumps(record), "\n", out)
    if not record["complete"]:
        raise SystemExit(f"INCOMPLETE: {failed} conversations failed; see kora.log, then --resume {out}")


if __name__ == "__main__":
    main()
