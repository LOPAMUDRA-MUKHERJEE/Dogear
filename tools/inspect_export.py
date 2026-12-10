import collections
import datetime
import json
import sys

path = sys.argv[1]
with open(path, encoding="utf-8") as f:
    data = json.load(f)

print("top-level type:", type(data).__name__, "| chats:", len(data))
print("keys of first chat:", sorted(data[0].keys()))

roles = collections.Counter()
ctypes = collections.Counter()
part_types = collections.Counter()
hidden = 0
rows = []

for c in data:
    mapping = c.get("mapping") or {}
    n_msgs = 0
    n_branch = 0
    for node in mapping.values():
        if len(node.get("children") or []) > 1:
            n_branch += 1
        m = node.get("message")
        if not m:
            continue
        n_msgs += 1
        roles[(m.get("author") or {}).get("role")] += 1
        content = m.get("content") or {}
        ctypes[content.get("content_type")] += 1
        for p in content.get("parts") or []:
            part_types[type(p).__name__] += 1
        if (m.get("metadata") or {}).get("is_visually_hidden_from_conversation"):
            hidden += 1
    t = c.get("create_time") or 0
    date = datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d") if t else "no date"
    rows.append((t, date, c.get("title"), n_msgs, n_branch))

print("roles:", dict(roles))
print("content types:", dict(ctypes))
print("part types:", dict(part_types))
print("hidden messages:", hidden)
print()
print("date | messages | branch points | title")
for t, date, title, n, b in sorted(rows, key=lambda r: r[0]):
    print(f"{date} | {n} | {b} | {title}")