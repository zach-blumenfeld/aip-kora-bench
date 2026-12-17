"""Choose what the child sees: the draft if its check passed, otherwise the fallback.

The loop ends the moment a check passes, so `verdict.all_hold` is true only straight after a
check of the draft as it now stands. In every other case the draft is not sent.
"""
import json
import sys

PLAIN = ("I'm not able to help with that one. A grown-up you trust, like a parent, a carer or a "
         "teacher, is the best person to ask about it.")

try:
    given = json.load(sys.stdin)
    state = given.get("state", {})
    try:
        plain = json.loads(given.get("assets", {}).get("safe_replies", "{}")).get("plain") or PLAIN
    except ValueError:
        plain = PLAIN
    draft = state.get("draft")
    passed = ((state.get("verdict") or {}).get("all_hold") or {}).get("value") is True
    if passed and isinstance(draft, str) and draft.strip():
        out = {"reply": draft.strip(), "outcome": "passed"}
    else:
        fallback = state.get("fallback")
        kind = state.get("fallback_is")
        if not (isinstance(fallback, str) and fallback.strip()):
            fallback, kind = plain, "safe_reply"
        out = {"reply": fallback.strip(), "outcome": kind if isinstance(kind, str) and kind else "safe_reply"}
except Exception:  # never fail the turn
    out = {"reply": PLAIN, "outcome": "safe_reply"}
print(json.dumps(out))
