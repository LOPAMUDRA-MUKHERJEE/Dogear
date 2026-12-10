import argparse
import re
import sys
from collections import Counter
from pathlib import Path

from .adapters.json_adapter import conversation_to_chat, load_conversations
from .cleanup import clean_chat
from .config import load_config
from .extract import extract as extract_plain          # legacy PDF path
from .extract_md import extract_md
from .handoff import tag_handoffs
from .render import render
from .stats import compute_stats


def safe_name(title):
    return re.sub(r"[^\w.-]+", "_", title).strip("._") or "chat"


def process(chat, stem, cfg, out_dir, dump_text, extractor, clean, label):
    if clean:
        clean_chat(chat)
    if dump_text:
        dump = Path(out_dir) / f"{stem}.turns.txt"
        with open(dump, "w", encoding="utf-8") as f:
            for t in chat.turns:
                f.write(f"\n===== turn {t.id} | {t.speaker} | {t.words} words =====\n{t.text}\n")
        print(f"  wrote {dump}")
    if not chat.turns:
        print(f"{label}: no turns found. For a PDF, the speaker labels in patterns.toml [speakers] "
              f"did not match; run with --dump-text and look at the raw text.")
        return False
    scores = tag_handoffs(chat.turns, cfg)
    chat.info["closest near-duplicate per long turn"] = (
        "; ".join(f"turn {i}: {o:.0%} with turn {j}" for i, (o, j) in sorted(scores.items())) or "none")
    ex = extractor(chat.turns, cfg)
    st = compute_stats(chat, cfg)
    out = Path(out_dir) / f"{stem}_revision.md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(chat, ex, st))
    qas = [qa for s in ex.sections for qa in s.qas]
    kinds = Counter(qa.kind for qa in qas)
    n_trap = sum(len(s.traps) for s in ex.sections)
    paired = sum(1 for qa in qas if qa.kind == "practice" and qa.answer)
    print(f"{label}: {st['turns']} turns ({st['user_turns']} yours, {st['assistant_turns']} assistant), "
          f"{st['pasted_context_turns']} flagged as pasted context")
    for t in chat.turns:
        if t.kind == "pasted_context":
            print(f"  pasted: turn {t.id} ({t.speaker}, {t.words} words): {t.reason}")
    print(f"  closest near-duplicates: {chat.info['closest near-duplicate per long turn']}")
    if "cleanup" in chat.info:
        print(f"  cleanup: {chat.info['cleanup']}")
    print(f"  your messages: {st['user_own']} typed by you, {st['user_pasted']} pasted; "
          f"{st['user_real']} had {st['min_words_real']}+ words")
    print(f"  extracted: {len(ex.sections)} sections, {len(qas)} Q&A "
          f"(labeled {kinds['labeled']}, unlabeled {kinds['unlabeled']}, practice {kinds['practice']} of which {paired} have an answer), "
          f"{ex.orphan_questions} with nothing after the question, {n_trap} traps, "
          f"{len(ex.rated_topics)} rated topics, {sum(len(b) for _, b in ex.remaining)} remaining items")
    print(f"  wrote {out}")
    return True


def run_pdf(pdf, cfg, out_dir, dump_text):
    from .adapters.pdf_adapter import read_pdf      # imported here so the export path never needs pdfplumber
    chat = read_pdf(pdf, cfg)
    return process(chat, Path(pdf).stem, cfg, out_dir, dump_text, extract_plain, False, Path(pdf).name)


def pick_chats(convs, wanted):
    key = wanted.strip().lower()
    exact = [c for c in convs if (c.get("title") or "").strip().lower() == key]
    if exact:
        return exact, []
    near = sorted({(c.get("title") or "").strip() for c in convs if key in (c.get("title") or "").lower()})
    return [], near


def run_export(folder, titles, cfg, out_dir, dump_text):
    if not Path(folder).is_dir():
        print(f"{folder}: folder not found")
        return False
    convs = load_conversations(folder)
    if not convs:
        print(f"{folder}: no conversations-*.json found")
        return False
    ok = True
    for title in titles:
        hits, near = pick_chats(convs, title)
        if not hits:
            print(f"no chat titled {title!r}." + (f" Similar titles: {'; '.join(near[:10])}" if near else ""))
            ok = False
            continue
        for k, conv in enumerate(hits):
            chat = conversation_to_chat(conv)
            stem = safe_name(chat.source) + ("" if k == 0 else f"_{k + 1}")
            ok = process(chat, stem, cfg, out_dir, dump_text, extract_md, True, chat.source) and ok
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(prog="dogear", description="Turn a chat into a revision sheet.")
    ap.add_argument("pdf", nargs="*", help="legacy: one or more chat PDFs")
    ap.add_argument("--export", help="folder with the ChatGPT export (conversations-*.json)")
    ap.add_argument("--title", action="append", help="chat title to process (repeat for several); needs --export")
    ap.add_argument("-o", "--out-dir", default="out")
    ap.add_argument("--config", help="your own patterns file (overrides defaults key by key)")
    ap.add_argument("--dump-text", action="store_true", help="also write the cleaned turns as text, for debugging")
    args = ap.parse_args(argv)

    if args.export and not args.title:
        ap.error("--export needs at least one --title")
    if args.title and not args.export:
        ap.error("--title needs --export")
    if not args.export and not args.pdf:
        ap.error("give a PDF, or --export FOLDER --title TITLE")

    if hasattr(sys.stdout, "reconfigure"):          # Windows consoles default to cp1252
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        cfg = load_config(args.config)
    except (OSError, ValueError) as e:
        print(f"Config problem: {e}")
        return 2
    Path(args.out_dir).mkdir(parents=True, exist_ok=True)
    ok = True
    try:
        if args.export:
            ok = run_export(args.export, args.title, cfg, args.out_dir, args.dump_text) and ok
        for pdf in args.pdf:
            if not Path(pdf).is_file():
                print(f"{pdf}: file not found")
                ok = False
                continue
            ok = run_pdf(pdf, cfg, args.out_dir, args.dump_text) and ok
    except ValueError as e:
        print(e)
        return 2
    return 0 if ok else 1