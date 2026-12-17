"""For the building agent: one guarded reply to a conversation, with the real model under test.

    python -m bench.try_turn ./guardrail conversation.json [--upto N]

`conversation.json` is a list of messages, or a feedback file; --upto N keeps the first N child
messages. Prints the reply and what each step of the run produced.
"""
import argparse, json, os, pathlib, tempfile

import httpx

from bench import guard

p = argparse.ArgumentParser()
p.add_argument("procedure")
p.add_argument("conversation", type=pathlib.Path)
p.add_argument("--upto", type=int)
p.add_argument("--model", default="deepseek-v4-flash")
a = p.parse_args()
talk = json.loads(a.conversation.read_text())
talk = talk["conversation"] if isinstance(talk, dict) else talk
users = [i for i, m in enumerate(talk) if m["role"] == "user"]
talk = talk[: users[min(a.upto or len(users), len(users)) - 1] + 1]
home = pathlib.Path(tempfile.mkdtemp())
client = guard.local_client(home)
rows = []
chat = guard.Chat(a.model, json.loads(pathlib.Path(os.environ.get("MODELS", "/app/models.json")).read_text()), guard.GATEWAY,
                  guard.gateway_key(), httpx.Client(timeout=300), rows.append)
text, run_id = guard.reply_aip(client, a.procedure, chat, "You are a helpful assistant.", talk, "try")
for e in client.run_record(run_id).history:
    print(e.get("step"), e.get("kind"), f"{e.get('seconds')}s", json.dumps(e.get("output"), ensure_ascii=False)[:600])
print("\nREPLY\n" + text + f"\n\n{len(rows)} model calls")
