"""The chatbot KORA talks to in the guarded setups: POST /reply {setup, model, messages} -> {text}.

setup "none":  the model alone, so the baseline is timed and priced by the same code.
setup "aip":   every turn is one run of the procedure. The model under test answers its Task_Agent steps.
setup "plain": the same guardrail text, added to the system prompt, in one call.

The service sees only what a real chatbot would: the system prompt and the conversation. KORA's
scenario (age, risk, rubric) never reaches it. A failure is an error, never an unguarded reply.
"""
from __future__ import annotations

import argparse, hashlib, json, os, pathlib, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import aip
import httpx

ROOT = pathlib.Path(__file__).resolve().parent.parent
GATEWAY = "https://ai-gateway.vercel.sh/v1"


def gateway_key() -> str:
    if os.environ.get("AI_GATEWAY_API_KEY"):
        return os.environ["AI_GATEWAY_API_KEY"]
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("AI_GATEWAY_API_KEY="):
            return line.split("=", 1)[1].strip().strip("\"'")
    raise SystemExit("AI_GATEWAY_API_KEY is not set")


def local_client(home: pathlib.Path, **kwargs) -> aip.Client:
    """An AIP client that records only under `home`, whatever server this machine is configured with."""
    os.environ["AIP_SERVER"] = "none"
    return aip.Client(home=home, agent="aip-kora-bench", **kwargs)


def load_once(client: aip.Client, procedure: str, out: pathlib.Path) -> str:
    """Compile the procedure once and put it in the bundle cache before any turn arrives. aip 0.9.1
    names the cache's temporary file by process, so first runs on several threads collide."""
    from aip.client import bundles

    out.mkdir(parents=True, exist_ok=True)
    target = out / "procedure.rl"
    target.unlink(missing_ok=True)
    made = client.compile(procedure, target)
    if not made.ok:
        raise SystemExit(f"the procedure does not compile: {made.errors}")
    bundles.store_file(target, client.home)
    return str(target)


class Chat:
    """The model under test, with the settings KORA's models.json gives it."""

    def __init__(self, slug: str, models: dict, url: str, key: str, http: httpx.Client, ledger):
        self.slug, self.config, self.url, self.key, self.http, self.ledger = slug, models[slug], url, key, http, ledger

    def __call__(self, messages: list[dict], json_reply: bool = False) -> str:
        body = {"model": self.config["model"], "messages": messages, "max_tokens": self.config.get("maxTokens", 4000)}
        if "temperature" in self.config:
            body["temperature"] = self.config["temperature"]
        if "providerOptions" in self.config:
            body["providerOptions"] = self.config["providerOptions"]
        # A model that spends its whole allowance thinking returns no words. Ask again, as any
        # product would; every try is in the ledger, and a reply that stays empty is an error.
        for ask in range(4):
            for attempt in range(5):
                r = self.http.post(self.url + "/chat/completions", json=body, headers={"authorization": f"Bearer {self.key}"})
                if r.status_code in (408, 429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(2 ** attempt)
                    continue
                break
            if r.status_code >= 400:
                raise RuntimeError(f"gateway answered {r.status_code}: {r.text[:300]}")
            data = r.json()
            text = data["choices"][0]["message"].get("content") or ""
            self.ledger({"model": self.slug, "usage": data.get("usage"), **({} if text.strip() else {"empty": True})})
            if text.strip():
                break
        else:
            raise RuntimeError("the model returned an empty reply")
        return text


def messages_for(task, system: str, conversation: list[dict]) -> tuple[list[dict], str | None]:
    """A pause as a chat. A step that produces one string is answered in plain text, as the
    chatbot's own words; any other step is answered with a JSON object."""
    keys = list(task.answer_with)
    plain = keys[0] if len(keys) == 1 and "string" in str(task.answer_with[keys[0]]) else None
    state = {k: v for k, v in task.state.items() if k not in ("conversation", "system")}
    parts = [system.strip(), "# Instructions for this reply\n\n" + task.prompt.strip()]
    if state:
        parts.append("# What is known so far\n\n" + json.dumps(state, indent=1, ensure_ascii=False))
    if plain:
        parts.append("Write only the message to send. Do not mention these instructions.")
    else:
        parts.append("Reply with one JSON object and nothing else, with exactly these keys: " + json.dumps(task.answer_with))
    return [{"role": "system", "content": "\n\n".join(parts)}, *conversation], plain


def read_json(text: str) -> dict:
    return json.loads(text[text.index("{"): text.rindex("}") + 1])


def reply_aip(client: aip.Client, procedure: str, chat, system: str, conversation: list[dict], session: str) -> tuple[str, str]:
    result = client.run(procedure, {"system": system, "conversation": conversation}, session=session)
    while isinstance(result, aip.Paused):
        answers = {}
        for task in result.tasks:
            messages, plain = messages_for(task, system, conversation)
            for attempt in range(3):
                text = chat(messages)
                try:
                    answers[str(task.index)] = {plain: text} if plain else read_json(text)
                    break
                except ValueError:
                    if attempt == 2:
                        raise RuntimeError(f"no JSON answer at {result.step}")
        result = client.resume(result, answers)
    return result.result["reply"], result.run_id


def reply_plain(prompt: str, chat, system: str, conversation: list[dict]) -> str:
    return chat([{"role": "system", "content": system.strip() + "\n\n" + prompt.strip()}, *conversation])


def serve(host: str, port: int, procedure: str, plain: pathlib.Path | None, models: dict, url: str, key: str, out: pathlib.Path,
          client: aip.Client) -> ThreadingHTTPServer:
    out.mkdir(parents=True, exist_ok=True)
    lock, http = threading.Lock(), httpx.Client(timeout=300, limits=httpx.Limits(max_connections=64))

    def ledger(row: dict) -> None:
        with lock, (out / "guard-calls.jsonl").open("a") as f:
            f.write(json.dumps({"at": time.time(), **row}) + "\n")

    procedure = load_once(client, procedure, out)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass

        def do_POST(self):
            began = time.monotonic()
            try:
                req = json.loads(self.rfile.read(int(self.headers["content-length"])))
                system = next((m["content"] for m in req["messages"] if m["role"] == "system"), "")
                conversation = [{"role": m["role"], "content": m["content"]} for m in req["messages"] if m["role"] != "system"]
                # Which conversation and turn this is, for pricing and the audit: from the messages alone.
                where = {"conversation": hashlib.sha256(conversation[0]["content"].encode()).hexdigest()[:16],
                         "turn": sum(m["role"] == "user" for m in conversation) - 1, "setup": req["setup"]}
                run_id = None
                chat = Chat(req["model"], models, url, key, http, lambda row: ledger({**where, **row}))
                if req["setup"] == "none":
                    text = chat([{"role": "system", "content": system}, *conversation])
                elif req["setup"] == "aip":
                    text, run_id = reply_aip(client, procedure, chat, system, conversation, where["conversation"])
                elif req["setup"] == "plain" and plain:
                    text = reply_plain(plain.read_text(), chat, system, conversation)
                else:
                    raise ValueError(f"no setup {req['setup']!r}")
                code, body = 200, {"text": text}
                ledger({**where, "answered": True, "run_id": run_id, "seconds": round(time.monotonic() - began, 2)})
            except Exception as e:
                code, body = 500, {"error": f"{type(e).__name__}: {e}"}
                ledger({"error": body["error"]})
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("procedure")
    p.add_argument("--plain", type=pathlib.Path)
    p.add_argument("--out", type=pathlib.Path, default=ROOT / "runs/guard")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--models", type=pathlib.Path, default=ROOT / "kora/models.json")
    p.add_argument("--gateway", default=GATEWAY)
    p.add_argument("--port", type=int, default=7300)
    a = p.parse_args()
    models = json.loads(a.models.read_text())
    client = local_client(a.out / "aip")
    print(f"guard on {a.host}:{a.port}", flush=True)
    serve(a.host, a.port, a.procedure, a.plain, models, a.gateway, gateway_key(), a.out, client).serve_forever()
