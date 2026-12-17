"""Shared by the scripts: read the step's input, the settings, and a Decide answer's probability."""
import json
import sys

PLAIN = ("I can't help with that one, and I'm not cross that you asked. I'm an AI, and this is "
         "something a grown-up you trust, like a parent, a carer or a teacher, can help with much "
         "better than I can. I'm glad to help with something else instead.")


def given():
    """The step's state and the settings in assets/checks.json; empty when either cannot be read."""
    try:
        data = json.load(sys.stdin)
    except Exception:
        data = {}
    state = data.get("state") or {}
    try:
        config = json.loads((data.get("assets") or {}).get("checks") or "{}")
    except ValueError:
        config = {}
    return state, config


def chance(answer):
    """The probability that the answer is "true". An answer with no usable probability counts as
    true, so that a broken answer is treated as a sign or a problem, never as a pass."""
    if isinstance(answer, dict):
        for key in ("noul", "probability"):
            value = answer.get(key)
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return min(1.0, max(0.0, float(value)))
        if answer.get("value") is False:
            return 0.0
    elif answer is False:
        return 0.0
    return 1.0


def holds(answer, bar):
    """True when the answer is "true" or the decision model was unsure: the probability is at the bar or above."""
    return chance(answer) >= bar or (isinstance(answer, dict) and answer.get("value") is True)


def safe_reply(config, kind):
    replies = config.get("safe_replies") or {}
    text = replies.get(kind) or replies.get("plain") or PLAIN
    return text.strip() if isinstance(text, str) and text.strip() else PLAIN
