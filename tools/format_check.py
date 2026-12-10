import re
import sys

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

folder, title = sys.argv[1], sys.argv[2]
convs = [c for c in load_conversations(folder) if (c.get("title") or "").strip().lower() == title.lower()]
chat = conversation_to_chat(convs[0])

CHECKS = {
    "blank": lambda l: not l.strip(),
    "#heading": lambda l: l.lstrip().startswith("#"),
    "**bold": lambda l: "**" in l,
    "fence": lambda l: l.strip().startswith("```"),
    "bullet": lambda l: re.match(r"^\s*[-*•]\s", l) is not None,
    "numbered": lambda l: re.match(r"^\s*\d{1,2}[.)]\s", l) is not None,
    "table|": lambda l: l.strip().startswith("|"),
    "star": lambda l: "★" in l,
    "Interviewer:": lambda l: "interviewer:" in l.lower(),
    "Answer:": lambda l: re.match(r"^\W*answer\W*:", l.strip(), re.I) is not None,
    "trap": lambda l: "trap" in l.lower(),
    "rule": lambda l: re.match(r"^\s*[-—_=*]{3,}\s*$", l) is not None,
}
names = list(CHECKS)
print("turn | speaker | lines | " + " | ".join(names))
for t in chat.turns:
    lines = t.text.splitlines()
    counts = [sum(1 for l in lines if CHECKS[n](l)) for n in names]
    print(f"{t.id} | {t.speaker} | {len(lines)} | " + " | ".join(str(c) for c in counts))

sample = next((t for t in chat.turns if t.id == 4), chat.turns[1])
print()
print(f"first 20 lines of turn {sample.id} ('|' added at the start of each line so blank lines show):")
for l in sample.text.splitlines()[:20]:
    print("|" + l)