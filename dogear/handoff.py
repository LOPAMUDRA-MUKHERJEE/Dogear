"""Find pasted context (handoff blocks) by near-duplicate text and length, not by keywords."""
import re


def _shingles(text, k):
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i:i + k]) for i in range(max(0, len(w) - k + 1))}


def tag_handoffs(turns, cfg):
    """Marks turns as pasted_context. Returns {turn_id: (best_overlap, other_turn_id)}
    for every long turn, so you can see how close the call was."""
    h = cfg["handoff"]
    k = h["shingle_size"]
    big = [t for t in turns if t.words >= h["min_words"]]
    sh = {t.id: _shingles(t.text, k) for t in big}
    reasons, best = {}, {}

    for i, a in enumerate(big):
        for b in big[i + 1:]:
            A, B = sh[a.id], sh[b.id]
            if not A or not B:
                continue
            overlap = len(A & B) / min(len(A), len(B))
            for x, y in ((a.id, b.id), (b.id, a.id)):
                if overlap > best.get(x, (0.0, 0))[0]:
                    best[x] = (overlap, y)
            if overlap >= h["containment"]:
                reasons.setdefault(a.id, []).append(f"{overlap:.0%} overlap with turn {b.id}")
                reasons.setdefault(b.id, []).append(f"{overlap:.0%} overlap with turn {a.id}")

    for t in turns:
        if t.speaker == "user" and t.words >= h["long_user_words"]:
            reasons.setdefault(t.id, []).append(f"long user paste ({t.words} words)")

    if turns:
        last = turns[-1]
        if last.speaker == "assistant" and last.doc_block:
            reasons.setdefault(last.id, []).append("document block as the last turn")

    for t in turns:
        if t.id in reasons:
            t.kind = "pasted_context"
            t.reason = "; ".join(reasons[t.id])
    return best