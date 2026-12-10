import sys

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations
from dogear.cleanup import clean_chat
from dogear.config import load_config
from dogear.extract_md import extract_md
from dogear.handoff import tag_handoffs

folder = sys.argv[1] if len(sys.argv) > 1 else "data/export"
cfg = load_config()
for c in load_conversations(folder):
    title = c.get("title") or ""
    if not title.upper().startswith("AON"):
        continue
    chat = conversation_to_chat(c)
    has = {t.id for t in chat.turns if ":::writing" in t.text}
    if not has:
        continue
    clean_chat(chat)
    best = tag_handoffs(chat.turns, cfg)
    n = len(chat.turns)
    for t in chat.turns:
        if t.id not in has or t.kind != "normal":
            continue
        ex = extract_md([t], cfg)
        qas = sum(len(s.qas) for s in ex.sections)
        traps = sum(len(s.traps) for s in ex.sections)
        ov, other = best.get(t.id, (0.0, 0))
        prev = chat.turns[t.id - 2] if t.id >= 2 else None
        prev_words = prev.words if prev else 0
        prev_snip = " ".join(prev.text.split()[:12]) if prev else ""
        first_head = next((l.strip()[:60] for l in t.text.splitlines() if l.lstrip().startswith("#")), "")
        print(f"{title} | turn {t.id} of {n} | {t.words} words | sections {len(ex.sections)} | Q&A {qas} | traps {traps} | "
              f"closest overlap {ov:.0%} with turn {other}")
        print(f"    first heading: {first_head}")
        print(f"    previous message ({prev_words} words): {prev_snip}")