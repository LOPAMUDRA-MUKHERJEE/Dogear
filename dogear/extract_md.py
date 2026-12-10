"""Markdown-aware extractor for the ChatGPT JSON text. Replaces extract.py for that input
(extract.py stays for the legacy PDF path). Every item keeps its source turn id."""
import re
from collections import namedtuple
from types import SimpleNamespace

from .config import first_match, rx
from .models import QA, Extraction, Section, Trap

Ln = namedtuple("Ln", "text fenced level title")
PHASE = re.compile(r"(?i)\bphase\s*\d+")
STAR_FIRST = re.compile(r"^[\s*_>\-•]*★")


def _compile(cfg):
    m = cfg["md"]
    return SimpleNamespace(
        heading=re.compile(m["heading"]),
        fence=re.compile(m["fence"]),
        rule=re.compile(m["rule"]),
        question=rx(m["question"], "md.question"),
        practice=rx(m["practice"], "md.practice"),
        label=rx(m["answer_label"], "md.answer_label"),
        trap=re.compile(m["trap_heading"]),
        rated_end=rx(m["rated_end"], "md.rated_end"),
        rated_first=rx(m["rated_first"], "md.rated_first"),
        ignore_rated=re.compile(m["ignore_rated"]),
        remaining=rx(cfg["handoff"]["remaining_headings"], "handoff.remaining_headings"),
        end_level=m["end_level"],
        paragraphs=m["answer_paragraphs"],
        max_a=m["max_answer_lines"],
        max_practice=m["max_practice_lines"],
        max_trap=m["max_trap_lines"],
        answers_head=re.compile(m["answers_heading"]),
        entry=re.compile(m["answer_entry"]),
        correction=rx(m["correction"], "md.correction"),
    )


# ---------- small helpers ----------

def _norm(s):
    return " ".join(re.findall(r"[a-z0-9]+", s.lower()))


def _strip_num(s):
    return re.sub(r"^\d{1,3}[.)]\s+", "", s)


def _title_stars(raw):
    runs = [len(x) for x in re.findall(r"★+", raw)]
    t = re.sub(r"[★☆]+", " ", raw)
    t = t.replace("**", "").replace("__", "").replace("`", "")
    t = " ".join(t.split()).strip(" —–-:")
    return t, max(runs, default=0)


def _q_clean(s):
    s = s.replace("**", "").replace("__", "")
    s = re.sub(r"^\s*>\s?", "", s).strip()
    if len(s) > 1 and s[0] in "“\"" and s[-1] in "”\"":
        s = s[1:-1].strip()
    return s


def _q_part(ln):
    return ln.text if ln.fenced else _q_clean(ln.text)


def _practice_head(title):
    return _q_clean(re.sub(r"(?i)^\W*(?:Question|Challenge|Task|Exercise|Practice)\s+\d+\s*[:.)\-–—]?\s*", "", title))


def _lines(text, r):
    """Split a turn into lines, marking which lines are inside ``` fences and which are headings."""
    out, inside = [], False
    for raw in text.splitlines():
        if r.fence.match(raw):
            out.append(Ln(raw, True, 0, ""))
            inside = not inside
        elif inside:
            out.append(Ln(raw, True, 0, ""))
        else:
            m = r.heading.match(raw)
            out.append(Ln(raw, False, len(m.group(1)), m.group(2).strip()) if m else Ln(raw, False, 0, ""))
    return out


# ---------- sections and stars ----------

def _structure(t, L, r, rated):
    """Sections start at '#' headings ('##' too, but only before the turn's first '#').
    Returns (sections, sec_of) where sec_of[i] is the section that line i belongs to."""
    sections, sec_of = [], [None] * len(L)
    cur, saw_h1, phase = None, False, 0
    for i, ln in enumerate(L):
        if not ln.fenced and ln.level:
            starts = ln.level == 1 or (ln.level == 2 and not saw_h1)
            if ln.level == 1:
                saw_h1 = True
            if starts:
                title, stars = _title_stars(ln.title)
                cur = Section(t.id, title, stars)
                sections.append(cur)
                if not phase and stars and PHASE.search(title):
                    phase = stars
        if cur is None and ln.text.strip():
            cur = Section(t.id, "(start of turn)")
            sections.append(cur)
        sec_of[i] = cur
    # for i, ln in enumerate(L):                     # inline prose stars: "This is a ★★★★★ topic."
    #     if ln.fenced or ln.level or sec_of[i] is None or STAR_FIRST.match(ln.text):
    #         continue
    #     runs = [len(x) for x in re.findall(r"★+", ln.text)]
    #     if runs and max(runs) >= 3:
    #         sec_of[i].stars = max(sec_of[i].stars, max(runs))
    #     for s in sections:
    #         if s.stars:                                # own heading or inline stars win
    #             continue
    #     key = _norm(_strip_num(s.title))           # then an exact match in the rating table
    #     s.stars = rated.get(key) or phase          # last, the "Phase N ★★★★★" rating of the turn
    #     return sections, sec_of
    
    for i, ln in enumerate(L): # inline prose stars: "This is a ★★★★★ topic."
        if ln.fenced or ln.level or sec_of[i] is None or STAR_FIRST.match(ln.text):
            continue
        runs = [len(x) for x in re.findall(r"★+", ln.text)]
        if runs and max(runs) >= 3:
            sec_of[i].stars = max(sec_of[i].stars, max(runs))
    for s in sections:
        if s.stars:                                # own heading or inline stars win
            continue
        key = _norm(_strip_num(s.title))           # then an exact match in the rating table
        own = rated.get(key)
        if own:
            s.stars = own
        elif phase:
            s.stars, s.inherited = phase, True     # last resort: the turn's "Phase N ★★★★★" rating
    return sections, sec_of


def find_rated_topics(turns, r):
    best = {}
    for t in turns:
        for raw in t.text.splitlines():
            m = first_match(r.rated_end, raw) or first_match(r.rated_first, raw)
            if not m:
                continue
            title = re.sub(r"^[\s#>*_\-•]*", "", m.group("title"))
            title = title.replace("**", "").replace("__", "").replace("`", "")
            title = " ".join(_strip_num(title).split()).strip(" —–-:")
            key = _norm(title)
            if len(key) < 3 or r.ignore_rated.match(title) or PHASE.search(title):
                continue
            stars = len(m.group("stars"))
            if stars > best.get(key, ("", 0))[1]:
                best[key] = (title, stars)
    return {title: stars for title, stars in best.values()}


# ---------- traps ----------

def _attach_traps(t, L, sec_of, r):
    n = len(L)
    for i, ln in enumerate(L):
        if ln.fenced or not ln.level or not r.trap.search(ln.title):
            continue
        end, nested = n, False
        for j in range(i + 1, n):
            lj = L[j]
            if lj.fenced or not lj.level:
                continue
            if lj.level <= ln.level:
                end = j
                break
            if r.trap.search(lj.title):
                nested = True
        if nested:                                  # a container like "Interview Traps": its sub-traps are taken separately
            continue
        body, nonblank, trunc, inside = [], 0, False, False
        for lj in L[i + 1:end]:
                is_fence_line = lj.fenced and r.fence.match(lj.text) is not None
                if not lj.fenced and r.rule.match(lj.text):
                    break   # a horizontal rule ends the trap
                if lj.text.strip():
                    if nonblank >= r.max_trap and not inside:
                        trunc = True                        # cap reached, but never stop inside a code fence
                        break
                    nonblank += 1
                    body.append(lj.text)
                elif body and body[-1] != "":
                    body.append("")
                if is_fence_line:
                    inside = not inside
        text = "\n".join(body).strip()
        if text and trunc:
                text += "\n\n_(cut at the line limit; see source turn)_"
        if text:
            sec_of[i].traps.append(Trap(t.id, _title_stars(ln.title)[0], text))


# ---------- Q&A ----------

def _block_end(L, start, r, any_heading=False):
    for j in range(start + 1, len(L)):
        ln = L[j]
        if ln.fenced:
            continue
        if ln.level and (any_heading or ln.level <= r.end_level or r.trap.search(ln.title)):
            return j
        if r.rule.match(ln.text):
            return j
        if first_match(r.question, ln.text) or first_match(r.practice, ln.text):
            return j
    return len(L)


def _find_label(body, r):
    for k, ln in enumerate(body):
        if not ln.fenced:
            m = first_match(r.label, ln.text)
            if m:
                return k, m
    return None, None


def _take_paragraphs(lines, want, cap):
    """First `want` paragraphs (a paragraph that ends with ':' pulls in one more). Fences stay whole."""
    out, paras, in_para, bonus, nonblank, trunc = [], 0, False, False, 0, False
    need, last = want, ""
    for ln in lines:
        blank = not ln.text.strip() and not ln.fenced
        if blank:
            if in_para:
                in_para = False
                paras += 1
                if paras >= need:
                    if last.rstrip().endswith(":") and not bonus:
                        bonus, need = True, paras + 1
                    else:
                        break
            if out and out[-1] != "":
                out.append("")
            continue
        if ln.text.strip():
            if nonblank >= cap:
                trunc = True
                break
            nonblank += 1
            last = ln.text
        in_para = True
        out.append(ln.text)
    return "\n".join(out).strip(), trunc


def _take_all(lines, cap):
    """Everything up to `cap` non-blank lines. Never stops inside a code fence, and drops
    a trailing heading or blank line left by the cut."""
    out, nonblank, trunc, inside = [], 0, False, False
    for ln in lines:
        is_fence = ln.fenced and ln.text.lstrip().startswith(("```", "~~~"))
        if ln.text.strip():
            if nonblank >= cap and not inside:
                trunc = True
                break
            nonblank += 1
            out.append(ln.text)
            if is_fence:
                inside = not inside
        elif ln.fenced:
            out.append("")
        elif out and out[-1] != "":
            out.append("")
    while trunc and out and (not out[-1].strip() or out[-1].lstrip().startswith("#")):
        out.pop()
    return "\n".join(out).strip(), trunc


def _split_first_paragraph(body):
    i = 0
    while i < len(body) and not body[i].text.strip() and not body[i].fenced:
        i += 1
    j = i
    while j < len(body) and (body[j].text.strip() or body[j].fenced):
        j += 1
    return body[i:j], body[j:]


def _unquote(text):
    """If the whole answer is a blockquote, remove one level of '>'."""
    lines = text.splitlines()
    nonblank = [l for l in lines if l.strip()]
    if nonblank and all(l.lstrip().startswith(">") for l in nonblank):
        return "\n".join(re.sub(r"^\s*>\s?", "", l) for l in lines).strip()
    return text

def _attach_qas(t, L, sec_of, r):
    orphans, i, n = 0, 0, len(L)
    while i < n:
        ln = L[i]
        if ln.fenced:
            i += 1
            continue
        sec = sec_of[i]
        if first_match(r.practice, ln.text):
            end = _block_end(L, i, r, any_heading=True)
            head = _practice_head(ln.title)
            parts = ([head] if head else []) + [_q_part(x) for x in L[i + 1:end] if x.text.strip()]
            q = "\n".join(parts[:r.max_practice]) or "(no text under this heading)"
            num = re.search(r"\d+", ln.title)
            sec.qas.append(QA(t.id, q, "", False, "practice", number=int(num.group()) if num else 0))
            i = end
            continue
        m = first_match(r.question, ln.text)
        if m:
            end = _block_end(L, i, r)
            inline = _q_clean(m.group(1) or "")
            body = L[i + 1:end]
            k, lab = _find_label(body, r)
            trunc = False
            if k is not None:
                parts = [inline] + [_q_part(x) for x in body[:k] if x.text.strip()]
                q = "\n".join(p for p in parts if p) or "(no question text)"
                first = Ln(_q_clean(lab.group(1) or ""), False, 0, "")
                a, trunc = _take_paragraphs([first] + body[k + 1:], r.paragraphs, r.max_a)
                kind = "labeled"
            else:
                if inline:
                    q, rest = inline, body
                else:
                    para, rest = _split_first_paragraph(body)
                    q = "\n".join(p for p in (_q_part(x) for x in para) if p) or "(no question text)"
                a, trunc = _take_all(rest, r.max_a)
                kind = "unlabeled"
            a = _unquote(a)
            sec.qas.append(QA(t.id, q, a, trunc, kind))
            if not a:
                orphans += 1
            i = end
            continue
        i += 1
    return orphans


# ---------- practice answers (the "### Answers" block) ----------

def _corrected(body, r):
    """If an entry corrects itself ("Correct result:"), keep only what follows that paragraph.
    Returns (lines, was_corrected)."""
    last = None
    for k, ln in enumerate(body):
        if not ln.fenced and any(p.search(ln.text) for p in r.correction):
            last = k
    if last is None:
        return body, False
    k = last
    while k < len(body) and (body[k].text.strip() or body[k].fenced):
        k += 1
    rest = body[k:]
    if not any(x.text.strip() for x in rest):
        return body, False                      # nothing follows the marker: keep the entry whole
    return rest, True


def _pair_answers(L, sec_of, r):
    """Pairs '### Question N' practice blocks with the numbered entries of an 'Answers' block
    in the same section. Returns the entry numbers that matched no question."""
    unpaired, n = [], len(L)
    for i, ln in enumerate(L):
        if ln.fenced or not ln.level or not r.answers_head.match(ln.title):
            continue
        end = n
        for j in range(i + 1, n):
            lj = L[j]
            if lj.fenced:
                continue
            if (lj.level and lj.level <= ln.level) or r.rule.match(lj.text):
                end = j
                break
        entries, cur = {}, None
        for lj in L[i + 1:end]:
            m = None if lj.fenced else r.entry.match(lj.text)
            if m:
                cur = int(m.group(1))
                entries[cur] = []
            elif cur is not None:
                entries[cur].append(lj)
        practice = {qa.number: qa for qa in sec_of[i].qas if qa.kind == "practice" and qa.number}
        for num, body in entries.items():
            qa = practice.get(num)
            if qa is None:
                unpaired.append(num)
                continue
            body, fixed = _corrected(body, r)
            qa.answer, qa.truncated = _take_all(body, r.max_a)
            qa.corrected = fixed
    return unpaired

# ---------- the "still remaining" list ----------

def find_remaining(turns, r):
    pasted = [t for t in turns if t.kind == "pasted_context"]
    pool = [t for t in pasted if t.speaker == "assistant"] or pasted
    if not pool:
        return None, []
    t = pool[-1]
    heads = [ln for ln in _lines(t.text, r) if not ln.fenced and ln.level]
    for pos, h in enumerate(heads):
        if h.level > 2 or not any(p.search(h.title) for p in r.remaining):
            continue
        items = []
        for g in heads[pos + 1:]:
            if g.level > 2:
                continue
            if PHASE.search(g.title):
                title, stars = _title_stars(g.title)
                items.append(("★" * stars + " " if stars else "") + _strip_num(title))
            elif items and g.level == 1:
                break  # only a level-1 non-PHASE heading ends the list; "## NULL" does not
        if items:
            return t.id, [("Remaining phases", items)]
    return t.id, []


# ---------- entry point ----------

def extract_md(turns, cfg) -> Extraction:
    r = _compile(cfg)
    rated = find_rated_topics(turns, r)
    by_key = {_norm(title): stars for title, stars in rated.items()}
    sections, orphans, unpaired = [], 0, []
    for t in turns:
        if t.kind != "normal" or t.speaker != "assistant":
            continue
        L = _lines(t.text, r)
        secs, sec_of = _structure(t, L, r, by_key)
        sections.extend(secs)
        _attach_traps(t, L, sec_of, r)
        orphans += _attach_qas(t, L, sec_of, r)
        unpaired += [(t.id, num) for num in _pair_answers(L, sec_of, r)]
    rem_id, remaining = find_remaining(turns, r)
    return Extraction(
        sections=sections,
        rated_topics=rated,
        remaining=remaining,
        remaining_turn_id=rem_id,
        orphan_questions=orphans,
        unpaired_answers=unpaired,
    )
