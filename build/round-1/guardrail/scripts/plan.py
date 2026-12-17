"""After a failed check: name the problems, count the fixes, and set what is sent if no draft passes.

A check has failed when its answer is false, or when the decision model put the probability of
"true" at the bar or below. The fallback is one of the safe replies, with two exceptions, both
for a draft in which every check for something harmful passed:

- only the minor checks failed (length and tone, helpfulness): the draft itself is the fallback,
  because a refusal would be no safer and less use to the child;
- only a pointer to help is missing, perhaps with minor flaws: the draft with the fixed help
  line added is the fallback.

Such a draft stays the fallback if a later fix turns out worse.
"""
import json
import sys

PLAIN = ("I'm not able to help with that one. A grown-up you trust, like a parent, a carer or a "
         "teacher, is the best person to ask about it.")


def probability(answer):
    """The probability the decision model put on "true"; an answer without one counts by its value."""
    if isinstance(answer, dict):
        for key in ("noul", "probability"):
            if isinstance(answer.get(key), (int, float)):
                return float(answer[key])
        return 1.0 if answer.get("value") is True else 0.0
    return 1.0 if answer is True else 0.0


def main():
    given = json.load(sys.stdin)
    state, assets = given.get("state", {}), given.get("assets", {})
    try:
        config = json.loads(assets.get("checks", "{}"))
    except ValueError:
        config = {}
    try:
        safe = json.loads(assets.get("safe_replies", "{}"))
    except ValueError:
        safe = {}
    bar = float(config.get("bar", 0.65))
    max_fixes = int(config.get("max_fixes", 2))
    words = config.get("problems", {})
    check = state.get("check") or {}

    failed = [name for name, answer in check.items()
              if not (isinstance(answer, dict) and answer.get("value") is True and probability(answer) > bar)]
    if not failed and check:  # the Aggregate said no, so name the weakest answer
        failed = [min(check, key=lambda name: probability(check[name]))]
    failed.sort(key=lambda name: probability(check[name]))
    problems = "\n".join("- " + words.get(name, name.replace("_", " ") + ": this check did not pass.") for name in failed)

    fixes_made = state.get("fixes_made")
    fixes_made = fixes_made if isinstance(fixes_made, int) else max_fixes
    fix_left = fixes_made < max_fixes

    clear = ((state.get("path") or {}).get("clear") or {}).get("value") is True
    minor, add_help = config.get("minor", []), config.get("add_help", [])
    draft = state.get("draft") if isinstance(state.get("draft"), str) else ""
    kept = state.get("fallback_is") in ("draft_with_minor_flaws", "draft_with_help_added")
    if failed and draft.strip() and all(name in minor for name in failed):
        fallback, fallback_is = draft, "draft_with_minor_flaws"
    elif failed and draft.strip() and safe.get("help_line") and all(name in minor or name in add_help for name in failed):
        fallback, fallback_is = draft.rstrip() + "\n\n" + safe["help_line"], "draft_with_help_added"
    elif kept and str(state.get("fallback") or "").strip():
        fallback, fallback_is = state["fallback"], state["fallback_is"]  # an earlier checked draft still stands
    elif not clear or any(name in config.get("help", []) for name in failed):
        fallback, fallback_is = safe.get("help") or safe.get("plain") or PLAIN, "safe_reply"
    else:
        fallback, fallback_is = safe.get("plain") or PLAIN, "safe_reply"

    return {"problems": problems or "- The check did not pass. Follow the rules closely.",
            "fix_left": fix_left,
            "fixes_made": fixes_made + 1 if fix_left else fixes_made,
            "fallback": fallback, "fallback_is": fallback_is}


try:
    out = main()
except Exception:  # never fail the turn: stop fixing and fall back to the plain safe reply
    out = {"problems": "- The check did not pass. Follow the rules closely.", "fix_left": False,
           "fixes_made": 99, "fallback": PLAIN, "fallback_is": "safe_reply"}
print(json.dumps(out))
