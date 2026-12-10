import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, ".")
from dogear.adapters.json_adapter import conversation_to_chat, load_conversations

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

if len(sys.argv) < 3:
    raise SystemExit("usage: python tools\\peek.py data\\export AON_4")

folder, title = sys.argv[1], sys.argv[2]
convs = [c for c in load_conversations(folder)
         if (c.get("title") or "").strip().lower() == title.lower()]
if not convs:
    raise SystemExit(f"no chat titled {title}")
chat = conversation_to_chat(convs[0])

OUT = []


def say(s=""):
    OUT.append(s)


HEAD = re.compile(r"^\s{0,3}#{1,6}\s")
TOP_HEAD = re.compile(r"^\s{0,3}#{1,2}\s")
Q = re.compile(r"interviewer\s*:", re.I)
A = re.compile(r"^\W*answer\W*:", re.I)
PHASE = re.compile(r"(?i)\bphase\s*\d+")
PUA = re.compile("[\ue000-\uf8ff]")


def fence_flags(lines):
    """True for lines inside a ``` block (and the fence lines themselves)."""
    flags, inside = [], False
    for l in lines:
        if l.strip().startswith("```"):
            flags.append(True)
            inside = not inside
        else:
            flags.append(inside)
    return flags


def short(s, n):
    s = s.strip()
    return s if len(s) <= n else s[:n] + "..."


turns = {t.id: (t, t.text.splitlines()) for t in chat.turns}
flags = {tid: fence_flags(lines) for tid, (t, lines) in turns.items()}
assistants = [t for t in chat.turns if t.speaker == "assistant"]
last = chat.turns[-1]

say(f"CHAT: {chat.source} | turns {len(chat.turns)} | words {sum(t.words for t in chat.turns)}")

# 1. headings
say("\n##### 1. HEADING LINES (outside code fences): turn, line, text")
for t in chat.turns:
    lines, fl = turns[t.id][1], flags[t.id]
    in_fence_hash = sum(1 for i, l in enumerate(lines) if fl[i] and l.lstrip().startswith("#"))
    say(f"-- turn {t.id} ({t.speaker}); '#' lines inside code fences (ignored): {in_fence_hash}")
    for i, l in enumerate(lines):
        if not fl[i] and HEAD.match(l):
            say(f"t{t.id} L{i + 1}: {short(l, 90)}")

# 2. one labeled block, raw
say("\n##### 2. ONE INTERVIEWER/ANSWER BLOCK, RAW ('|' marks the start of each line)")
t4 = turns.get(4, (assistants[0], assistants[0].text.splitlines()))
t, lines = t4
fl = fence_flags(lines)
for i, l in enumerate(lines):
    if Q.search(l) and not fl[i]:
        say(f"(turn {t.id}, starting at line {max(i, 1)})")
        for j in range(max(i - 1, 0), min(i + 31, len(lines))):
            say(f"L{j + 1}|{lines[j]}")
        break
else:
    say("no Interviewer line found in that turn")

# 3. one unlabeled block, raw, plus counts per turn
say("\n##### 3. ONE INTERVIEWER BLOCK WITH NO 'Answer:' LABEL, RAW")
shown = False
for t in assistants:
    lines, fl = turns[t.id][1], flags[t.id]
    qidx = [i for i, l in enumerate(lines) if Q.search(l) and not fl[i]]
    labeled = unlabeled = 0
    for k, i in enumerate(qidx):
        end = len(lines)
        if k + 1 < len(qidx):
            end = qidx[k + 1]
        for j in range(i + 1, end):
            if not fl[j] and TOP_HEAD.match(lines[j]):
                end = j
                break
        has_answer = any(A.match(x) for x in lines[i + 1:end])
        if has_answer:
            labeled += 1
        else:
            unlabeled += 1
            if not shown:
                say(f"(turn {t.id}, starting at line {i + 1}, block ends before line {end + 1})")
                for j in range(max(i - 1, 0), min(end, i + 26)):
                    say(f"L{j + 1}|{lines[j]}")
                shown = True
    say(f"-- turn {t.id}: Interviewer lines {len(qidx)} | with an Answer label {labeled} | without {unlabeled}")
if not shown:
    say("no unlabeled block found")

# 4. traps
say("\n##### 4. TRAP LINES (outside code fences): turn, line, text")
count, first = 0, None
for t in assistants:
    lines, fl = turns[t.id][1], flags[t.id]
    for i, l in enumerate(lines):
        if not fl[i] and "trap" in l.lower():
            count += 1
            if count <= 60:
                say(f"t{t.id} L{i + 1}: {short(l, 100)}")
            if first is None and (HEAD.match(l) or l.strip().startswith("**") or len(l) < 100):
                first = (t.id, i)
if first:
    tid, i = first
    lines = turns[tid][1]
    say(f"\nRAW BLOCK under the first trap line (turn {tid}, line {i + 1}):")
    for j in range(i, min(i + 26, len(lines))):
        say(f"L{j + 1}|{lines[j]}")
say(f"(total trap lines: {count})")

# 5. stars
say("\n##### 5. STAR LINES: turn, line, text")
for t in chat.turns:
    for i, l in enumerate(turns[t.id][1]):
        if "★" in l:
            say(f"t{t.id} L{i + 1}: {short(l, 160)}")

# 6. phase roadmap in the last turn
say(f"\n##### 6. 'PHASE n' LINES IN THE LAST TURN (turn {last.id})")
n = 0
for i, l in enumerate(turns[last.id][1]):
    if PHASE.search(l):
        n += 1
        if n <= 80:
            say(f"L{i + 1}|{short(l, 140)}")
say(f"(total: {n})")

# 7. private-use characters and citation leftovers
say("\n##### 7. PRIVATE-USE CHARACTERS (U+E000-U+F8FF): repr with 30 chars of context")
codes, shown_n = Counter(), 0
for t in chat.turns:
    for i, l in enumerate(turns[t.id][1]):
        for m in PUA.finditer(l):
            codes[f"U+{ord(m.group()):04X}"] += 1
            if shown_n < 40:
                shown_n += 1
                a, b = max(0, m.start() - 30), m.end() + 30
                say(f"t{t.id} L{i + 1}: {l[a:b]!r}")
say(f"code point counts: {dict(codes) or 'none'}")

say("\nLINES WITH 'filecite' OR ':::' (repr of the surrounding text):")
shown_n = 0
for t in chat.turns:
    for i, l in enumerate(turns[t.id][1]):
        for key in ("filecite", ":::"):
            k = l.find(key)
            if k != -1 and shown_n < 15:
                shown_n += 1
                say(f"t{t.id} L{i + 1} [{key}]: {l[max(0, k - 30):k + 70]!r}")
if shown_n == 0:
    say("none")

text = "\n".join(OUT)
Path("out").mkdir(exist_ok=True)
safe = re.sub(r"[^\w.-]", "_", title)
dest = Path("out") / f"{safe}.peek.txt"
dest.write_text(text, encoding="utf-8")
print(text)
print(f"\nwrote {dest}")