"""One pass over the assistant's lesson turns: sections, traps, Q&A pairs, star ratings,
and the 'what is left' list from the handoff. Every item keeps its source turn id."""
import re
from types import SimpleNamespace

from .config import first_match, group1, rx
from .models import QA, Extraction, Section, Trap

STAR_RUN = re.compile(r"★+")


def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))


def _title_and_stars(line):
    m = STAR_RUN.search(line)
    title = re.sub(r"\s*[★☆]+\s*", " ", line).strip()
    return title, (len(m.group()) if m else 0)


def find_rated_topics(turns, cfg):
    pats = rx(cfg["stars"]["rated_topic"], "stars.rated_topic")
    best = {}                                   # normalized key -> (title, stars)
    for t in turns:
        for line in t.text.splitlines():
            m = first_match(pats, line)
            if not m:
                continue
            title = re.sub(r"^\d+[.)]\s*", "", m.group("title").strip(" -–:•*#"))
            key, stars = _norm(title), len(m.group("stars"))
            if len(key) >= 3 and stars > best.get(key, ("", 0))[1]:
                best[key] = (title, stars)
    return best


def _stars_for(title, rated):
    n = _norm(title)
    if len(n) < 4:
        return 0
    return max((s for k, (_, s) in rated.items() if len(k) >= 4 and (k in n or n in k)), default=0)


def _compile(cfg):
    qa = cfg["qa"]
    return SimpleNamespace(
        heading=rx(cfg["sections"]["heading"], "sections.heading"),
        trap=rx(cfg["traps"]["marker"], "traps.marker"),
        q=rx(qa["question"], "qa.question"),
        a=rx(qa["answer"], "qa.answer"),
        end=rx(qa["end"], "qa.end"),
        max_q=qa["max_question_lines"],
        max_a=qa["max_answer_lines"],
        max_trap=cfg["traps"]["max_lines"],
        first_sentence=qa.get("answer_mode", "first_sentence") == "first_sentence",
        sent_end=re.compile(qa.get("sentence_end", r"[.!?]\s*$")),
    )


def _question_text(lines):
    """For a question that never got an 'Answer:' line: keep up to the first line ending in '?'."""
    lines = [x for x in lines if x]
    out = []
    for x in lines:
        out.append(x)
        if x.rstrip().endswith("?"):
            return " ".join(out)
    return lines[0] if lines else "(no question text)"


def _scan_turn(t, r, sections):
    st = {"sec": None, "mode": None, "q": [], "a": [], "trap": [], "trap_title": "",
          "trunc": False, "orphans": 0}

    def sec():
        if st["sec"] is None:
            st["sec"] = Section(t.id, "(no heading)")
            sections.append(st["sec"])
        return st["sec"]

    def close():
        if st["mode"] == "a":
            q = " ".join(x for x in st["q"] if x).strip() or "(no question line)"
            sec().qas.append(QA(t.id, q, "\n".join(st["a"]).strip(), st["trunc"]))
        elif st["mode"] == "trap":
            sec().traps.append(Trap(t.id, st["trap_title"], "\n".join(st["trap"]).strip()))
        elif st["mode"] == "q":                       # question with no 'Answer:' line: keep it, flagged
            sec().qas.append(QA(t.id, _question_text(st["q"]), "", False))
            st["orphans"] += 1
        st.update(mode=None, q=[], a=[], trap=[], trap_title="", trunc=False)

    def add_blank(buf):
        if buf and buf[-1] != "":
            buf.append("")

    for line in t.text.splitlines():
        s = line.strip()
        if not s:
            if st["mode"] == "a":
                add_blank(st["a"])
            elif st["mode"] == "trap":
                add_blank(st["trap"])
            continue
        if first_match(r.end, line):
            close()
            continue
        if first_match(r.heading, line):
            close()
            title, stars = _title_and_stars(s)
            st["sec"] = Section(t.id, title, stars)
            sections.append(st["sec"])
            if first_match(r.trap, line):            # a heading that is itself a trap
                st.update(mode="trap", trap_title=title)
            continue
        m_star = STAR_RUN.search(s)
        if m_star and len(m_star.group()) >= 3 and st["sec"] is not None:
            st["sec"].stars = max(st["sec"].stars, len(m_star.group()))   # "This is a ★★★★★ topic."
        if first_match(r.trap, line):
            close()
            st.update(mode="trap", trap_title=s)
            continue
        m = first_match(r.q, line)
        if m:
            close()
            st.update(mode="q", q=[group1(m)])
            continue
        m = first_match(r.a, line)
        if m:
            if st["mode"] != "q":
                close()
                st["q"] = []
            first = group1(m)
            st.update(mode="a", a=[first] if first else [], trunc=False)
            if first and r.first_sentence and r.sent_end.search(first):
                close()
            continue
        mode = st["mode"]
        if mode == "q":
            st["q"].append(s)
            if len(st["q"]) > r.max_q:               # no answer marker ever came
                close()
        elif mode == "a":
            if sum(1 for x in st["a"] if x) >= r.max_a:
                st["trunc"] = True
            else:
                st["a"].append(s)
                if r.first_sentence and r.sent_end.search(s):
                    close()
        elif mode == "trap":
            if sum(1 for x in st["trap"] if x) >= r.max_trap:
                close()
            else:
                st["trap"].append(s)
    close()
    return st["orphans"]


def find_remaining(turns, cfg):
    """From the last handoff (preferring the assistant's), grab text under 'remaining'-type headings."""
    pats = rx(cfg["handoff"]["remaining_headings"], "handoff.remaining_headings")
    stop = rx(cfg["sections"]["heading"], "sections.heading")
    cap = cfg["handoff"]["remaining_max_lines"]
    pasted = [t for t in turns if t.kind == "pasted_context"]
    pool = [t for t in pasted if t.speaker == "assistant"] or pasted
    if not pool:
        return None, []
    t = pool[-1]
    lines, blocks = t.text.splitlines(), []
    for i, line in enumerate(lines):
        s = line.strip()
        if s and len(s) <= 80 and any(p.search(s) for p in pats):
            body = []
            for nxt in lines[i + 1:]:
                ns = nxt.strip()
                if not ns:
                    continue
                if body and first_match(stop, nxt):
                    break
                body.append(ns)
                if len(body) >= cap:
                    break
            blocks.append((s, body))
    return t.id, blocks


def extract(turns, cfg) -> Extraction:
    r = _compile(cfg)
    rated = find_rated_topics(turns, cfg)
    sections, orphans = [], 0
    for t in turns:
        if t.kind == "normal" and t.speaker == "assistant":
            orphans += _scan_turn(t, r, sections)
    for s in sections:
        s.stars = max(s.stars, _stars_for(s.title, rated))
    rem_id, remaining = find_remaining(turns, cfg)
    return Extraction(
        sections=sections,
        rated_topics={title: stars for title, stars in rated.values()},
        remaining=remaining,
        remaining_turn_id=rem_id,
        orphan_questions=orphans,
    )