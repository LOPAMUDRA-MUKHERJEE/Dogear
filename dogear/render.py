from pathlib import Path
import re


def _title(t):
    """Lesson numbers like '18. ' mean nothing once sections are reordered."""
    return re.sub(r"^\d{1,3}[.)]\s+", "", t)

def _stars(n):
    return "★" * n if n else ""


def _quote(text):
    return "\n".join(("> " + l) if l.strip() else ">" for l in text.splitlines())


def _order(sections):
    """Flagged sections (stars or traps) first, most stars first; then original order."""
    idx = {id(s): i for i, s in enumerate(sections)}
    def key(s):
        own = 0 if s.inherited else s.stars
        flagged = own > 0 or bool(s.traps)
        return (0 if flagged else 1, -own, idx[id(s)])
    return sorted(sections, key=key)


def render(chat, ex, stats) -> str:
    name = chat.info.get("title") or Path(chat.source).stem
    L = [f"# Revision sheet: {name}", ""]

    L += ["## Weak spots first", ""]
    traps = [(s, t) for s in ex.sections for t in s.traps]
    if traps:
        L += ["### Traps the lesson flagged", ""]
        for s, t in traps:
            L += [f"**{_title(t.title)}** (turn {t.turn_id}, under: {_title(s.title)})", "", _quote(t.body) if t.body else "> (no text captured)", ""]
    if ex.rated_topics:
        L += ["### Topics the lesson rated by importance", ""]
        for title, n in sorted(ex.rated_topics.items(), key=lambda kv: -kv[1]):
            L.append(f"- {_stars(n)} {title}")
        L.append("")
    L += [f"### Your own messages that were more than {stats['min_words_real'] - 1} words (not pasted context)", ""]
    if stats["real_msgs"]:
        for tid, w, snip in stats["real_msgs"]:
            L.append(f"- turn {tid} ({w} words): {snip}")
    else:
        L.append("- none")
    L.append("")

    L += ["## Still remaining, according to the handoff", ""]
    if ex.remaining:
        L.append(f"_from turn {ex.remaining_turn_id}_")
        L.append("")
        for head, body in ex.remaining:
            L.append(f"**{head}**")
            L += [f"- {b}" for b in body]
            L.append("")
    else:
        L += ["Nothing found. Check `remaining_headings` in patterns.toml.", ""]

    L += ["## Self-quiz, by section", "",
          "_Where the chat had no \"Answer:\" label, the answer shown is the text that followed the question._", ""]
    n = 0
    for s in _order(ex.sections):
        if not s.qas:
            continue
        n += 1
        if s.stars and s.inherited:
            tag = f" _(phase {_stars(s.stars)})_"
        else:
            tag = f" {_stars(s.stars)}" if s.stars else ""
        L += [f"### {_title(s.title)}{tag}", ""]
        for i, qa in enumerate(s.qas, 1):

            if "\n" in qa.question:
                L += [f"**Q{i}.**", "", qa.question, ""]
            else:
                L += [f"**Q{i}.** {qa.question}", ""]
            if qa.answer:
                
                L.append(_quote(qa.answer))
            elif qa.kind == "practice":
                L.append("> (practice task: the chat gives the answer elsewhere; see source turn)")
            else:
                L.append("> (nothing after the question in the chat; see source turn)")
            if qa.truncated:
                L.append("> _(answer cut at the line limit; see source turn)_")
            if qa.corrected:
                L.append("> _(the chat first printed a wrong result, then corrected it; only the corrected one is shown. See source turn.)_")
            L += ["", f"_source: turn {qa.turn_id}_", ""]
    if n == 0:
        L += ["No Q&A pairs found. Check `[qa]` patterns and the report below.", ""]

    L += ["## Extraction report (check this against the chat)", ""]
    L.append(f"- turns: {stats['turns']} ({stats['user_turns']} yours, {stats['assistant_turns']} assistant), {stats['total_words']} words")
    for k, v in chat.info.items():
        L.append(f"- {k.replace('_', ' ')}: {v}")
    L.append(f"- question lines with no answer after them: {ex.orphan_questions}")
    if ex.unpaired_answers:
        L.append("- answer entries with no matching question: " + ", ".join(f"turn {t} no. {n}" for t, n in ex.unpaired_answers))
    L += ["", "**Pasted context (excluded from the notes):**"]
    pasted = [t for t in chat.turns if t.kind == "pasted_context"]
    L += [f"- turn {t.id} ({t.speaker}, {t.words} words): {t.reason}" for t in pasted] or ["- none"]
    L += ["", "**Assistant turns that produced no Q&A pair (possible silent drops):**"]
    with_qa = {qa.turn_id for s in ex.sections for qa in s.qas}
    miss = [t for t in chat.turns if t.speaker == "assistant" and t.kind == "normal" and t.id not in with_qa]
    L += [f"- turn {t.id} ({t.words} words)" for t in miss] or ["- none"]
    L += ["", "**Headings the script detected (if these look wrong, edit `[sections]`):**"]
    L += [f"- turn {s.turn_id}: {s.title} ({len(s.qas)} Q&A, {len(s.traps)} traps)" for s in ex.sections] or ["- none"]
    L.append("")
    return "\n".join(L)
