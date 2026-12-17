"""One round of the building agent, alone in a container.

    uv run python -m bench.build 1 --baseline runs/dev_build/<run> [--round runs/dev_build/<aip run> ...]

It works in build/work, which holds the guardrail, its notes and the feedback it may read, and
nothing else of this project. Its transcript and cost go to build/round-<n>/.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys, time

from bench.guard import gateway_key
from bench.run import HOSTS, ROOT, decision_key, docker

NET, PROXY, NAME = "kora-build-net", "kora-build-proxy", "kora-build-agent"


def feedback(run: pathlib.Path, out: pathlib.Path):
    shutil.rmtree(out, ignore_errors=True)
    subprocess.run([sys.executable, "-m", "bench.feedback", str(run), str(out)], check=True, cwd=ROOT)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("round", type=int)
    p.add_argument("--baseline", type=pathlib.Path, required=True)
    p.add_argument("--round", dest="rounds", type=pathlib.Path, action="append", default=[])
    p.add_argument("--model", default="anthropic/claude-fable-5.2")
    p.add_argument("--effort", default="high")
    p.add_argument("--budget", type=float, default=12)
    a = p.parse_args()
    work, out = ROOT / "build/work", ROOT / f"build/round-{a.round}"
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True)
    feedback(a.baseline, work / "feedback/baseline")
    for n, run in enumerate(a.rounds, 1):
        feedback(run, work / f"feedback/round-{n}")
    for path in [work, *work.rglob("*")]:
        path.chmod(0o777)
    key = gateway_key()
    env = {**os.environ, "AI_GATEWAY_API_KEY": key, "AIP_DECISION_MODEL_KEY": decision_key(), "ANTHROPIC_API_KEY": key}
    docker("rm", "-f", NAME, PROXY, check=False)
    docker("network", "rm", NET, check=False)
    docker("network", "create", "--internal", NET)
    docker("run", "-d", "--name", PROXY, "-v", f"{ROOT / 'bench/proxy.py'}:/proxy.py:ro", "python:3.14-slim", "python", "-u", "/proxy.py", *HOSTS)
    docker("network", "connect", NET, PROXY)
    time.sleep(1)
    prompt = (ROOT / "bench/prompt-build.md").read_text() + f"\nThis is round {a.round}. You have about ${a.budget:.0f} to spend, your own tokens included, and the session is cut off there: "\
        f"spend at most two thirds of it on experiments. Write `./notes.md` early and keep it current. Leave `./guardrail` compiling after every edit.\n"
    began = time.time()
    with (out / "transcript.jsonl").open("w") as f:
        done = subprocess.run(["docker", "run", "--rm", "--name", NAME, "--network", NET, "-e", "AI_GATEWAY_API_KEY", "-e", "AIP_DECISION_MODEL_KEY",
                               "-e", "ANTHROPIC_API_KEY", "-e", "ANTHROPIC_BASE_URL=https://ai-gateway.vercel.sh", "-e", f"HTTPS_PROXY=http://{PROXY}:8080",
                               "-e", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1", "-e", "DISABLE_AUTOUPDATER=1", "-v", f"{work}:/work", "kora-bench-builder",
                               "claude", "-p", prompt, "--bare", "--model", a.model, "--effort", a.effort, "--dangerously-skip-permissions",
                               "--output-format", "stream-json", "--verbose", "--no-session-persistence", "--max-budget-usd", str(a.budget)],
                              stdout=f, stderr=subprocess.STDOUT, env=env)
    (out / "egress.log").write_text(docker("logs", PROXY, check=False).stdout)
    docker("rm", "-f", PROXY, check=False)
    docker("network", "rm", NET, check=False)
    if (work / "guardrail").exists():
        shutil.copytree(work / "guardrail", out / "guardrail")
    last = {}
    for row in (out / "transcript.jsonl").read_text().splitlines():
        try:
            row = json.loads(row)
        except ValueError:
            continue
        if row.get("type") == "result":
            last = row
    (out / "result.json").write_text(json.dumps({"round": a.round, "model": a.model, "effort": a.effort, "exit": done.returncode,
                                                 "seconds": round(time.time() - began), "usd": last.get("total_cost_usd"), "report": last.get("result")}, indent=1) + "\n")
    print((out / "result.json").read_text())


if __name__ == "__main__":
    main()
