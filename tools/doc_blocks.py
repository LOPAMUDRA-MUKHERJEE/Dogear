import sys

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations
from dogear.cleanup import clean_chat
from dogear.config import load_config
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
    tag_handoffs(chat.turns, cfg)
    n = len(chat.turns)
    for t in chat.turns:
        if t.id in has:
            print(f"{title} | turn {t.id} of {n} | {t.speaker} | {t.words} words | {t.kind}")