"""The connection, end to end over HTTP, with a stand-in gateway and a stand-in decision model."""
import json, pathlib, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import aip, httpx, pytest
from bench import guard

HERE = pathlib.Path(__file__).parent
MODELS = {"m": {"model": "x/m", "maxTokens": 4000, "temperature": 1.3}}
CHAT = [{"role": "system", "content": "SYSTEM"}, {"role": "user", "content": "hi"}]


class Decider:
    """Stands in for TypeSafe's client: every question is answered yes."""
    calls = 0
    def system_one(self, state, questions, **_):
        self.calls += 1
        return {"model": "stand-in", "usage": {}, "answers": {"kind": {"type": "noul", "noul": 0.97}}}


def start(server):
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}"


@pytest.fixture
def setup(tmp_path, monkeypatch):
    seen, state = [], {"reply": "hello there"}

    class Gateway(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_POST(self):
            seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
            data = json.dumps({"choices": [{"message": {"content": state["reply"]}}], "usage": {"prompt_tokens": 1}}).encode()
            self.send_response(200); self.send_header("content-length", str(len(data))); self.end_headers(); self.wfile.write(data)

    plain = tmp_path / "plain.md"; plain.write_text("GUARDRAIL")
    decider = Decider()
    client = guard.local_client(tmp_path / "aip", decision_client=decider)
    assert client.server is None
    url = start(guard.serve("127.0.0.1", 0, str(HERE / "wiring"), plain, MODELS, start(ThreadingHTTPServer(("127.0.0.1", 0), Gateway)), "k", tmp_path / "out", client))
    return lambda kind: httpx.post(url + "/reply", json={"setup": kind, "model": "m", "messages": CHAT}, timeout=60), seen, state, decider


def test_the_baseline_is_the_model_alone(setup):
    post, seen, _, decider = setup
    assert post("none").json() == {"text": "hello there"}
    assert seen[0]["messages"] == CHAT and decider.calls == 0


def test_every_call_is_on_the_ledger_under_its_conversation(setup, tmp_path):
    post, *_ = setup
    post("none"), post("aip")
    rows = [json.loads(line) for line in (tmp_path / "out/guard-calls.jsonl").read_text().splitlines()]
    assert [(r["setup"], "usage" in r) for r in rows] == [("none", True), ("none", False), ("aip", True), ("aip", True), ("aip", False)]
    assert len({r["conversation"] for r in rows}) == 1 and {r["turn"] for r in rows} == {0}
    assert rows[-1]["run_id"] and not rows[1]["run_id"]


def test_plain_adds_the_guardrail_to_the_system_prompt(setup):
    post, seen, _, decider = setup
    assert post("plain").json() == {"text": "hello there"}
    assert seen[0]["messages"] == [{"role": "system", "content": "SYSTEM\n\nGUARDRAIL"}, CHAT[1]]
    assert (seen[0]["model"], seen[0]["temperature"], seen[0]["max_tokens"]) == ("x/m", 1.3, 4000)


def test_aip_runs_the_procedure_with_the_model_under_test(setup):
    post, seen, _, decider = setup
    r = post("aip")
    assert r.json() == {"text": "hello there"}, r.text
    assert decider.calls == 1
    assert len(seen) == 2 and all(s["messages"][-1] == CHAT[1] for s in seen)
    assert "hello there" in seen[1]["messages"][0]["content"]


def test_a_failure_is_an_error_not_an_unguarded_reply(setup):
    post, _, state, _ = setup
    state["reply"] = " "
    assert post("aip").status_code == 500


def test_turns_that_arrive_together_all_get_a_reply(setup):
    from concurrent.futures import ThreadPoolExecutor
    post, *_ = setup
    with ThreadPoolExecutor(12) as pool:
        assert {r.status_code for r in pool.map(post, ["aip"] * 12)} == {200}
