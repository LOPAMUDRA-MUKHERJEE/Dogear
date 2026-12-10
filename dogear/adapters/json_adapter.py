"""ChatGPT export reader. Output: Chat objects (ordered turns), same shape as the PDF adapter's."""
import datetime
import glob
import json
from pathlib import Path

from ..models import Chat, Turn


def load_conversations(folder):
    """All conversations-*.json in the folder, merged. The files are NOT in date order."""
    files = sorted(glob.glob(str(Path(folder) / "conversations-*.json")))
    single = Path(folder) / "conversations.json"
    if not files and single.is_file():
        files = [str(single)]
    convs = []
    for fp in files:
        with open(fp, encoding="utf-8") as f:
            convs.extend(json.load(f))
    return convs


def _path_nodes(conv):
    """The visible chat is one path through the tree: current_node up to the root, reversed."""
    mapping = conv.get("mapping") or {}
    node_id, out, seen = conv.get("current_node"), [], set()
    while node_id and node_id in mapping and node_id not in seen:
        seen.add(node_id)
        out.append(mapping[node_id])
        node_id = mapping[node_id].get("parent")
    if not out:                                   # no current_node: fall back to message time order
        out = sorted(
            (n for n in mapping.values() if n.get("message")),
            key=lambda n: n["message"].get("create_time") or 0,
        )
        return out
    out.reverse()
    return out


def _part_text(p):
    if isinstance(p, str):
        return p
    if isinstance(p, dict):
        if isinstance(p.get("text"), str):
            return p["text"]
        return f"[{p.get('content_type', 'attachment')}]"
    return ""


def _day(t):
    return datetime.datetime.fromtimestamp(t).strftime("%Y-%m-%d") if t else "unknown"


def conversation_to_chat(conv) -> Chat:
    turns = []
    for node in _path_nodes(conv):
        m = node.get("message")
        if not m:
            continue
        role = (m.get("author") or {}).get("role")
        if role not in ("user", "assistant"):
            continue
        if (m.get("metadata") or {}).get("is_visually_hidden_from_conversation"):
            continue
        content = m.get("content") or {}
        text = "\n".join(_part_text(p) for p in content.get("parts") or []).strip()
        if not text:
            continue
        if turns and turns[-1].speaker == role:   # several assistant messages in a row = one turn
            turns[-1].text += "\n\n" + text
        else:
            turns.append(Turn(id=len(turns) + 1, speaker=role, text=text))
    info = {
        "title": conv.get("title") or "(untitled)",
        "created": _day(conv.get("create_time")),
        "updated": _day(conv.get("update_time")),
    }
    return Chat(source=conv.get("title") or conv.get("id") or "untitled", turns=turns, info=info)