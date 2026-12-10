"""Strip export artifacts from turn text before extraction.
Unverified on real data: AON_4 had none of these. The counts are printed so you can see what it found."""
import re

_PU = "\ue000-\uf8ff"
PUA_RE = re.compile(f"[{_PU}]")
# "fileciteturn0file0L290-L303", with or without invisible private-use delimiters around the pieces
CITE = re.compile(
    f"[{_PU}]*(?:file)?cite(?:[{_PU}]*(?:turn\\d+[a-z]+\\d+|L\\d+(?:-L\\d+)?))+[{_PU}]*"
)
ZERO = re.compile("[\u200b\u200c\u200d\u2060\ufeff]")
# a lone ":::" line, or an opener like ':::writing{variant="document" id="58321"}'
COLON_ONLY = re.compile(r"(?m)^[ \t]*:::(?:[ \t]*|\w+\{[^\n]*\}[ \t]*)(?:\n|\Z)")
COLON_OTHER = re.compile(r"(?m)^[ \t]*:::\S")
DOC_OPEN = re.compile(r"(?m)^[ \t]*:::writing\b")   # real line, AON_2 t6: ':::writing{variant="document" id="58321"}'

def clean_text(text):
    n = {}
    text, n["citations"] = CITE.subn("", text)
    text, n["private_use"] = PUA_RE.subn("", text)
    text, n["zero_width"] = ZERO.subn("", text)
    text, n["colon_lines"] = COLON_ONLY.subn("", text)
    n["colon_other"] = len(COLON_OTHER.findall(text))   # ':::something' lines are left in place, only counted
    return text, n


def clean_chat(chat):
    """Cleans every turn in place. Returns the totals and stores a summary in chat.info."""
    total = {"citations": 0, "private_use": 0, "zero_width": 0, "colon_lines": 0, "colon_other": 0}
    for t in chat.turns:
        t.doc_block = bool(DOC_OPEN.search(t.text))
        t.text, n = clean_text(t.text)
        t.text = t.text.strip()
        for k, v in n.items():
            total[k] += v
    chat.info["cleanup"] = (
        f"citation tokens removed {total['citations']}, private-use chars removed {total['private_use']}, "
        f"zero-width chars removed {total['zero_width']}, ':::' lines removed {total['colon_lines']}, "
        f"':::text' lines left in place {total['colon_other']}"
    )
    return total