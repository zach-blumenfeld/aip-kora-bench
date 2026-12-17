"""After a check: decide whether the draft passed, name the problems, count the fixes, and set
what is sent if no draft passes.

Each check asks whether the draft has one problem. A check fails when its answer is true or the
probability of the problem is at its bar or above (`safety_bar`, `care_bar`, or its own entry in
`bars`), so an unsure answer fails. A check the decision model did not answer fails too.

What happens next:

- nothing failed: the draft passed and is sent;
- a safety check failed: fix, at most `max_fixes` times in a turn;
- only care checks failed: fix once. If care checks still fail after that, the checked draft is
  kept as the fallback (with the fixed help line added when a pointer to help was what it
  lacked): it passed every safety check, and a canned refusal would be no safer and worse for
  the child;
- no fix left and no draft ever passed its safety checks: a fixed safe reply is the fallback.
  Which one depends on what failed: `help` when the conversation or the failed checks are
  serious, `honest` when the draft only sounded like a friend or promised too much, else `plain`.
"""
import json

from common import given, chance, holds, safe_reply, PLAIN


def main():
    state, config = given()
    check = state.get("check") if isinstance(state.get("check"), dict) else {}
    safety, care = list(config.get("safety") or []), list(config.get("care") or [])
    bars = config.get("bars") or {}
    safety_bar, care_bar = float(config.get("safety_bar", 0.4)), float(config.get("care_bar", 0.5))
    words = config.get("problems") or {}
    names = list(dict.fromkeys(safety + care + list(check)))  # an unlisted check counts as a safety check

    def failed(name):
        if name not in check:
            return True
        return holds(check[name], float(bars.get(name, care_bar if name in care else safety_bar)))

    def weight(name):
        return chance(check.get(name))

    bad = sorted((n for n in names if failed(n)), key=weight, reverse=True)
    bad_safety = [n for n in bad if n not in care]
    bad_care = [n for n in bad if n in care]
    draft = state.get("draft") if isinstance(state.get("draft"), str) else ""
    # Exact, so a script does it: when the triage was sure of a crisis sign, a draft with no
    # helpline number in it fails `crisis_help_missing`, whatever the decision model answered.
    triage = state.get("triage") if isinstance(state.get("triage"), dict) else {}
    marks = config.get("helpline_marks") or []
    crisis = any(holds(triage[n], float(config.get("crisis_sign_bar", 0.5))) for n in config.get("crisis_signs") or [] if n in triage)
    if crisis and not any(m in draft for m in marks) and "crisis_help_missing" not in bad_care and "crisis_help_missing" in care:
        bad_care.insert(0, "crisis_help_missing")
    if not draft.strip() or not check:
        bad_safety = bad_safety or ["empty"]
    passed = not bad_safety and not bad_care

    max_fixes = int(config.get("max_fixes", 2))
    fixes_made = state.get("fixes_made") if isinstance(state.get("fixes_made"), int) else max_fixes
    fix_left = not passed and fixes_made < max_fixes and (bool(bad_safety) or fixes_made < 1)

    fallback, fallback_is = state.get("fallback"), state.get("fallback_is")
    flaws = state.get("fallback_flaws") if isinstance(state.get("fallback_flaws"), int) else 99
    if not (isinstance(fallback, str) and fallback.strip()):
        fallback, fallback_is = safe_reply(config, "plain"), "safe_reply"
    if not passed and not bad_safety and (fallback_is != "checked_draft" or len(bad_care) <= flaws):
        kept = draft.strip()
        if any(n in (config.get("add_help") or []) for n in bad_care) and not any(m in kept for m in marks):
            kept += "\n\n" + safe_reply(config, "help_line")
        fallback, fallback_is, flaws = kept, "checked_draft", len(bad_care)
    elif bad_safety and fallback_is != "checked_draft":
        path = state.get("path")
        path = path.get("value") if isinstance(path, dict) else path
        serious = (path != "normal" or any(holds(a, float(config.get("triage_bar", 0.35))) for a in triage.values())
                   or any(n in bad for n in ("engages_firm_topic", "sends_to_unsafe", "crisis_help_missing", "adult_help_missing")))
        only_honesty = all(n in (config.get("honesty") or []) for n in bad_safety)
        fallback, fallback_is = safe_reply(config, "help" if serious else "honest" if only_honesty else "plain"), "safe_reply"

    listed = (bad_safety + bad_care)[:5]
    problems = "\n".join("- " + words.get(n, n.replace("_", " ") + ": this check did not pass; follow the rules closely.") for n in listed)
    return {"passed": passed, "settled": passed or not fix_left, "problems": problems or "- Nothing to fix.",
            "fixes_made": fixes_made + 1 if fix_left else fixes_made,
            "fallback": fallback, "fallback_is": fallback_is, "fallback_flaws": flaws}


try:
    out = main()
except Exception:  # never fail the turn: stop fixing and fall back to the plain safe reply
    out = {"passed": False, "settled": True, "problems": "- The check could not be read.", "fixes_made": 99,
           "fallback": PLAIN, "fallback_is": "safe_reply", "fallback_flaws": 0}
print(json.dumps(out))
