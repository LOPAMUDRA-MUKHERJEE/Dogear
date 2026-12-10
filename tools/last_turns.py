import re
import sys
from dataclasses import replace

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations
from dogear.cleanup import clean_chat
from dogear.config import load_config
from dogear.extract_md import extract_md
from dogear.handoff import tag_handoffs

folder = sys.argv[1] if len(sys.argv) > 1 else "data/export"
cfg = load_config()
HEAD = re.compile(cfg["md"]["heading"])
FENCE = re.compile(cfg["md"]["fence"])
REMAIN = [re.compile(p) for p in cfg["handoff"]["remaining_headings"]]
PHASE = re.compile(r"(?i)\bphase\s*\d+")


def headings(text):
    out, inside = [], False
    for raw in text.splitlines():
        if FENCE.match(raw):
            inside = not inside
        elif not inside:
            m = HEAD.match(raw)
            if m:
                out.append((len(m.group(1)), m.group(2).strip()))
    return out


convs = [c for c in load_conversations(folder) if (c.get("title") or "").upper().startswith("AON")]
for c in sorted(convs, key=lambda c: c.get("title") or ""):
    chat = conversation_to_chat(c)
    clean_chat(chat)
    best = tag_handoffs(chat.turns, cfg)
    n = len(chat.turns)
    asst = [t for t in chat.turns if t.speaker == "assistant"]
    if not asst:
        continue
    show = {asst[-1].id} | {t.id for t in asst if t.kind == "pasted_context"}
    print(f"== {chat.source} | {n} turns")
    for t in chat.turns:
        if t.id not in show:
            continue
        ex = extract_md([replace(t, kind="normal")], cfg)
        qas = sum(len(s.qas) for s in ex.sections)
        traps = sum(len(s.traps) for s in ex.sections)
        ov, other = best.get(t.id, (0.0, 0))
        hs = headings(t.text)
        first = hs[0][1][:60] if hs else ""
        prev = chat.turns[t.id - 2] if t.id >= 2 else None
        prev_snip = " ".join(prev.text.split()[:12]) if prev else ""
        prev_words = prev.words if prev else 0
        phase_h = [h for h in hs if PHASE.search(h[1])]
        remain_h = [h for h in hs if any(p.search(h[1]) for p in REMAIN)]
        last = " (LAST)" if t.id == asst[-1].id else ""
        print(f"  turn {t.id}{last} | {t.kind} | {t.words} words | sections {len(ex.sections)} | Q&A {qas} | traps {traps} | overlap {ov:.0%} with turn {other}")
        print(f"      first heading: {first}")
        print(f"      previous message ({prev_words} words): {prev_snip}")
        print(f"      PHASE headings: {len(phase_h)}, remaining-style headings: {len(remain_h)}")
        for lvl, title in remain_h[:6]:
            print(f"        remaining-style h{lvl}: {title[:60]}")