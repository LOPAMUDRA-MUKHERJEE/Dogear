import datetime
import glob
import json
import re
import sys

folder = sys.argv[1]
FLAGS = {
    "aon": re.compile(r"\baon\b", re.I),
    "sqlphase": re.compile(r"sql phase", re.I),
    "interviewer": re.compile(r"interviewer:", re.I),
}


def day(t):
    return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d") if t else "none"


def chat_text(c):
    out = []
    for node in (c.get("mapping") or {}).values():
        m = node.get("message")
        if not m:
            continue
        for p in (m.get("content") or {}).get("parts") or []:
            if isinstance(p, str):
                out.append(p)
    return "\n".join(out)


files = sorted(glob.glob(folder + "/conversations-*.json"))
print("files found:", len(files))
rows = []
for fp in files:
    with open(fp, encoding="utf-8") as f:
        data = json.load(f)
    created = [c.get("create_time") or 0 for c in data]
    updated = [c.get("update_time") or 0 for c in data]
    recent = sum(1 for u in updated if u and datetime.datetime.fromtimestamp(u).year >= 2025)
    print(f"{fp.split(chr(92))[-1].split('/')[-1]} | chats {len(data)} | created {day(min(created))} to {day(max(created))} | last updated up to {day(max(updated))} | updated in 2025+: {recent}")
    for c in data:
        text = chat_text(c)
        hit = [k for k, rx in FLAGS.items() if rx.search(text)]
        rows.append((len(text.split()), day(c.get("create_time")), day(c.get("update_time")), hit, c.get("title"), fp[-8:-5]))

print()
print("chats that mention Aon / SQL Phase / Interviewer:  (file | created | updated | words | flags | title)")
for w, cr, up, hit, title, f in sorted(rows, key=lambda r: r[1]):
    if hit:
        print(f"{f} | {cr} | {up} | {w} | {','.join(hit)} | {title}")

print()
print("20 longest chats overall:")
for w, cr, up, hit, title, f in sorted(rows, reverse=True)[:20]:
    print(f"{f} | {cr} | {up} | {w} | {title}")

print()
print("chats created or updated in 2025 or later:")
for w, cr, up, hit, title, f in sorted(rows, key=lambda r: r[1]):
    if cr >= "2025" or up >= "2025":
        print(f"{f} | {cr} | {up} | {w} | {title}")