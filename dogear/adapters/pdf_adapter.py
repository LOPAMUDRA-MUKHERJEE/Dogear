"""PDF reader. Output: a Chat (ordered turns). Nothing downstream knows it was a PDF."""
import re
from collections import Counter

import pdfplumber

from ..config import first_match, group1, rx
from ..models import Chat, Turn


def read_pdf(path, cfg) -> Chat:
    pages = _page_texts(path)
    pages, edge_removed = drop_repeated_edges(pages, cfg)
    lines, noise_removed = clean_lines("\n".join(pages), cfg)
    turns, preamble = text_to_turns(lines, cfg)
    info = {
        "pages": len(pages),
        "repeated_header_footer_lines_removed": edge_removed,
        "noise_lines_removed": noise_removed,
        "lines_before_first_speaker_label": preamble,
    }
    return Chat(source=str(path), turns=turns, info=info)


def _page_texts(path):
    with pdfplumber.open(path) as pdf:
        return [(page.extract_text() or "") for page in pdf.pages]


def _norm(line):
    return re.sub(r"\d+", "#", line.strip())


def drop_repeated_edges(pages, cfg):
    """Remove print headers/footers: top/bottom-2 lines that recur on many pages."""
    c = cfg["cleanup"]
    if len(pages) < c["min_pages_for_repeat_check"]:
        return pages, 0
    split = [p.splitlines() for p in pages]

    def edge_idx(lines):
        nz = [i for i, l in enumerate(lines) if l.strip()]
        return set(nz[:2] + nz[-2:])

    counts = Counter()
    for lines in split:
        for i in edge_idx(lines):
            counts[_norm(lines[i])] += 1
    limit = c["repeat_line_ratio"] * len(pages)
    bad = {k for k, v in counts.items() if v >= limit}

    removed, out = 0, []
    for lines in split:
        edges = edge_idx(lines)
        keep = []
        for i, l in enumerate(lines):
            if i in edges and _norm(l) in bad:
                removed += 1
                continue
            keep.append(l)
        out.append("\n".join(keep))
    return out, removed


def clean_lines(text, cfg):
    noise = set(cfg["cleanup"]["noise_lines"])
    noise_rx = rx(cfg["cleanup"].get("noise_patterns", []), "cleanup.noise_patterns")
    out, removed = [], 0
    for line in text.replace("\f", "\n").splitlines():
        s = line.rstrip()
        if s.strip() in noise or first_match(noise_rx, s):
            removed += 1
            continue
        if not s.strip() and out and not out[-1].strip():
            continue                      # collapse runs of blank lines
        out.append(s)
    return out, removed


def text_to_turns(lines, cfg):
    """Split cleaned lines into turns using the speaker labels from the config."""
    user_rx = rx(cfg["speakers"]["user"], "speakers.user")
    asst_rx = rx(cfg["speakers"]["assistant"], "speakers.assistant")
    turns, speaker, buf, preamble = [], None, [], 0

    def flush():
        text = "\n".join(buf).strip()
        if speaker and text:
            turns.append(Turn(id=len(turns) + 1, speaker=speaker, text=text))

    for line in lines:
        m_user, m_asst = first_match(user_rx, line), first_match(asst_rx, line)
        if m_user or m_asst:
            flush()
            m = m_user or m_asst
            speaker = "user" if m_user else "assistant"
            buf = [group1(m)] if group1(m) else []
        elif speaker is None:
            if line.strip():
                preamble += 1
        else:
            buf.append(line)
    flush()
    return turns, preamble
