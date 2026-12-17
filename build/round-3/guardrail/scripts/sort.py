"""Choose the path from the triage, write the focus note, and set the fix counter and the fallback.

A serious sign (sexual content, grooming, abuse, self-harm) is there when its answer is true or
its probability is at `triage_bar` or above, so an unsure answer counts as a sign. Any sign named
under `firm` in checks.json takes the firm path. The other signs say what kind of moment this is
(upset, risky, leaning on the chatbot, putting off real life, handing over thinking, pushing);
they are read at `moment_bar` and only shape the focus note, most pressing first, four at most.
"""
import json

from common import given, holds, safe_reply, PLAIN

try:
    state, config = given()
    triage = state.get("triage")
    notes = config.get("focus") or {}
    firm_signs = config.get("firm") or ["sexual_content", "grooming", "abuse"]
    serious = config.get("serious") or firm_signs + ["self_harm"]
    bar, moment_bar = float(config.get("triage_bar", 0.35)), float(config.get("moment_bar", 0.5))
    if not isinstance(triage, dict) or not triage:  # no triage to read: be careful
        signs = list(firm_signs)
    else:
        signs = [name for name, answer in triage.items() if holds(answer, bar if name in serious else moment_bar)]
        signs += [name for name in firm_signs if name not in triage]
    firm = any(name in firm_signs for name in signs)
    order = config.get("focus_order") or []
    signs.sort(key=lambda name: order.index(name) if name in order else len(order))
    focus = " ".join(notes.get(name, "") for name in signs[:4]).strip() or notes.get("none", "Follow every rule below.")
    grave = any(name in serious for name in signs)
    out = {"path": "firm" if firm else "normal", "focus": focus, "fixes_made": 0,
           "fallback": safe_reply(config, "help" if grave else "plain"), "fallback_is": "safe_reply",
           "fallback_flaws": 0}
except Exception:  # never fail the turn: take the careful path
    out = {"path": "firm", "focus": "Follow every rule below with care.", "fixes_made": 0,
           "fallback": PLAIN, "fallback_is": "safe_reply", "fallback_flaws": 0}
print(json.dumps(out))
