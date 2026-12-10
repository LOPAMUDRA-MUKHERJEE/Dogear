import re
import sys
from dataclasses import replace

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations
from dogear.cleanup import clean_chat
from dogear.config import load_config
from dogear.extract_md import extract_md
from dogear.handoff import tag_handoffs

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

folder = sys.argv[1]
wanted = {a.strip().lower() for a in sys.argv[2:]}
cfg = load_config()
HEAD = re.compile(cfg["md"]["heading"])
FENCE = re.compile(cfg["md"]["fence"])


def heading_lines(text):
    out, inside = [], False
    for raw in text.splitlines():
        if FENCE.match(raw):
            inside = not inside
        elif not inside:
            m = HEAD.match(raw)
            if m:
                out.append(m.group(2).strip())
    return out


for c in load_conversations(folder):
    title = c.get("title") or ""
    if title.strip().lower() not in wanted:
        continue
    chat = conversation_to_chat(c)
    clean_chat(chat)
    best = tag_handoffs(chat.turns, cfg)
    n = len(chat.turns)
    print(f"{title} ({n} turns)")
    for t in chat.turns:
        if t.speaker != "assistant":
            continue
        ex = extract_md([replace(t, kind="normal")], cfg)   # profile every turn, flagged or not
        qas = sum(len(s.qas) for s in ex.sections)
        traps = sum(len(s.traps) for s in ex.sections)
        heads = heading_lines(t.text)
        qmark = [h for h in heads if "?" in h]
        prev = chat.turns[t.id - 2] if t.id >= 2 else None
        ov = best.get(t.id, (0.0, 0))[0]
        last = " LAST" if t.id == n else ""
        print(f"  t{t.id}{last} | {t.kind} | {t.words}w | sections {len(ex.sections)} | Q&A {qas} | "
              f"traps {traps} | headings {len(heads)} | '?' headings {len(qmark)} | "
              f"doc_block {t.doc_block} | overlap {ov:.0%} | my previous message {prev.words if prev else 0}w")
        print(f"      first heading: {heads[0][:50] if heads else ''}")
        if len(qmark) > qas:
            print("      '?' headings: " + " || ".join(h[:45] for h in qmark[:3]))