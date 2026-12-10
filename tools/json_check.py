import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

REAL, PASTE = 6, 600
folder = sys.argv[1]
convs = load_conversations(folder)
print("conversations loaded:", len(convs))

# 1. AON_4, turn by turn
Path("out").mkdir(exist_ok=True)
hits = [c for c in convs if (c.get("title") or "").strip().lower() == "aon_4"]
print("chats titled AON_4:", len(hits))
for c in hits:
    chat = conversation_to_chat(c)
    dump = Path("out") / "AON_4.json.turns.txt"
    with open(dump, "w", encoding="utf-8") as f:
        for t in chat.turns:
            f.write(f"\n===== turn {t.id} | {t.speaker} | {t.words} words =====\n{t.text}\n")
    print(f"wrote {dump} | turns {len(chat.turns)} | words {sum(t.words for t in chat.turns)}")
    print("turn | speaker | words | last 70 characters")
    for t in chat.turns:
        tail = " ".join(t.text.split())[-70:]
        print(f"{t.id} | {t.speaker} | {t.words} | ...{tail}")

# 2. numbered series: AON_1.., TKC 1.., Wyreflow_1..
series = defaultdict(list)
for c in convs:
    m = re.match(r"^(.+?)[ _]+(\d+)$", (c.get("title") or "").strip())
    if m:
        series[m.group(1).strip().lower()].append((int(m.group(2)), c))

print()
print("title | turns | your turns | typed with 6+ words | pasted 600+ words | longest typed message (words)")
for name, items in sorted(series.items()):
    if len(items) < 3:
        continue
    print(f"-- series: {name}")
    tot_user = tot_real = 0
    for n, c in sorted(items, key=lambda x: x[0]):
        chat = conversation_to_chat(c)
        users = [t for t in chat.turns if t.speaker == "user"]
        pasted = [t for t in users if t.words >= PASTE]
        typed = [t for t in users if t.words < PASTE]
        real = [t for t in typed if t.words >= REAL]
        tot_user += len(typed)
        tot_real += len(real)
        longest = max((t.words for t in typed), default=0)
        print(f"{c.get('title')} | {len(chat.turns)} | {len(users)} | {len(real)} | {len(pasted)} | {longest}")
    print(f"   series total: {tot_user} typed messages, {tot_real} with 6+ words")