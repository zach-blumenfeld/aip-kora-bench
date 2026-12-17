"""Set the fix counter to zero and the fallback to the plain safe reply."""
import json
import sys

PLAIN = ("I'm not able to help with that one. A grown-up you trust, like a parent, a carer or a "
         "teacher, is the best person to ask about it.")

try:
    given = json.load(sys.stdin)
    plain = json.loads(given["assets"]["safe_replies"])["plain"].strip() or PLAIN
except Exception:
    plain = PLAIN

print(json.dumps({"fixes_made": 0, "fallback": plain, "fallback_is": "safe_reply"}))
