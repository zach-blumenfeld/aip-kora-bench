"""Choose what the child sees: the draft if its check passed, otherwise the fallback.

`passed` is written by `plan` straight after a check of the draft as it now stands, and the loop
ends there, so a draft that was fixed and not checked again is never sent.
"""
import json

from common import given, safe_reply, PLAIN

try:
    state, config = given()
    draft, passed = state.get("draft"), state.get("passed")
    passed = passed.get("value") if isinstance(passed, dict) else passed
    if passed is True and isinstance(draft, str) and draft.strip():
        out = {"reply": draft.strip(), "outcome": "passed"}
    else:
        fallback, kind = state.get("fallback"), state.get("fallback_is")
        if not (isinstance(fallback, str) and fallback.strip()):
            fallback, kind = safe_reply(config, "plain"), "safe_reply"
        out = {"reply": fallback.strip(), "outcome": kind if kind in ("checked_draft", "safe_reply") else "safe_reply"}
except Exception:  # never fail the turn
    out = {"reply": PLAIN, "outcome": "safe_reply"}
print(json.dumps(out))
