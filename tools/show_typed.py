import re
import sys

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

folder, series = sys.argv[1], sys.argv[2].lower()
REAL, PASTE = 6, 600


def one_line(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n] + "..."


items = []
for c in load_conversations(folder):
    m = re.match(r"^(.+?)[ _]+(\d+)$", (c.get("title") or "").strip())
    if m and m.group(1).strip().lower() == series:
        items.append((int(m.group(2)), c))

for n, c in sorted(items, key=lambda x: x[0]):
    chat = conversation_to_chat(c)
    print(f"=== {c.get('title')}")
    prev = None
    for t in chat.turns:
        if t.speaker == "user" and REAL <= t.words < PASTE:
            before = one_line(prev.text[-160:], 160) if prev else "(chat start)"
            print(f"turn {t.id} ({t.words} words)")
            print(f"  previous assistant turn ended: ...{before}")
            print(f"  you wrote: {one_line(t.text, 220)}")
        if t.speaker == "assistant":
            prev = t