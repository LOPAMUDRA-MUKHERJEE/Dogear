from dogear.adapters.pdf_adapter import clean_lines, text_to_turns
from dogear.config import load_config
from dogear.extract import extract
from dogear.handoff import tag_handoffs
from dogear.models import Chat
from dogear.stats import compute_stats


def words_block(prefix, n_lines):
    return "\n".join(" ".join(f"{prefix}{i}x{j}" for j in range(10)) for i in range(n_lines))


def build(sample):
    cfg = load_config()
    lines, noise = clean_lines(sample, cfg)
    turns, _ = text_to_turns(lines, cfg)
    tag_handoffs(turns, cfg)
    return cfg, turns, noise


# Lines copied from the real AON_4 dump (shortened), PDF-style: no blank lines, hard-wrapped.
LESSON = """You said:
go
ChatGPT said:
SQL Phase 2 — Filtering & Sorting
1. SELECT + FROM
Interviewer: What does this query do?
SELECT name, salary
FROM employees;
Answer:
It retrieves the name and salary columns from the employees table.
Suppose:
id name salary
1 Lopa 70000
4. A Very Important SQL Trap: =
SQL uses:
=
for equality.
5. Strings Need Quotes
For text:
WHERE department = 'IT'
6. AND
Interviewer: What does AND mean?
Answer:
AND requires all specified conditions to be true.
Example:
SELECT *
7. OR
Interviewer: What does OR mean?
Answer:
OR requires at least one condition to be true.
12. NOT IN
Opposite:
There is an important NULL trap with NOT IN , which we'll handle properly when we
study NULL . Don't overthink it yet.
2. Why do we need a database?
Interviewer: What's the difference between a database and a DBMS?
Database DBMS
Stores organized data Manages the data
Data itself Software
Example: employee database Example: MySQL
Passive storage concept Provides operations
Database = house
SQL Phase 6 — Aggregation
This is a ★★★★★ interview topic.
Interviewer:
What is an aggregate function?
Answer:
An aggregate function performs a calculation over multiple rows and returns a
summarized result.
The five you absolutely need to know:
COUNT()
Sun, Aug 30 at 11:09 PM
"""


def test_real_style_lesson():
    cfg, turns, noise = build(LESSON)
    assert noise == 1                                    # the timestamp line
    ex = extract(turns, cfg)
    titles = [s.title for s in ex.sections]
    assert "7. OR" in titles and "6. AND" in titles      # short headings are found
    assert "2. Why do we need a database?" in titles     # question-mark headings are found
    assert not any(t in titles for t in ("SELECT", "COUNT()", "WHERE"))   # code is not a heading
    qas = {qa.question: qa for s in ex.sections for qa in s.qas}
    q_and = qas["What does AND mean?"]
    assert q_and.answer == "AND requires all specified conditions to be true."   # stops at sentence end
    assert "SELECT name, salary" in qas["What does this query do? SELECT name, salary FROM employees;"].question
    agg = qas["What is an aggregate function?"]
    assert agg.answer.endswith("summarized result.")
    orphan = qas["What's the difference between a database and a DBMS?"]
    assert orphan.answer == "" and ex.orphan_questions == 1   # kept, flagged, not dropped


def test_traps_are_precise():
    cfg, turns, _ = build(LESSON)
    ex = extract(turns, cfg)
    trap_titles = [t.title for s in ex.sections for t in s.traps]
    assert trap_titles == ["4. A Very Important SQL Trap: ="]      # the wrapped prose line is NOT a trap


def test_stars_from_heading_and_inline():
    sample = LESSON.replace("SQL Phase 2 — Filtering & Sorting", "SQL Phase 4 — JOINS ★★★★★")
    cfg, turns, _ = build(sample)
    ex = extract(turns, cfg)
    phase4 = next(s for s in ex.sections if "JOINS" in s.title)
    assert phase4.stars == 5 and "★" not in phase4.title
    phase6 = next(s for s in ex.sections if "Aggregation" in s.title)
    assert phase6.stars == 5                                    # from the inline "★★★★★ interview topic"


def test_partial_rewrite_handoff_is_flagged():
    base = [f"rule{i} alpha beta gamma delta epsilon zeta eta theta{i}" for i in range(80)]
    first = "\n".join(base)                                     # turn 1: old handoff
    # turn 12: rewritten handoff, every third line reworded
    second = "\n".join(l if i % 3 else f"changed{i} words here are all new{i} and different{i} ok" for i, l in enumerate(base))
    sample = f"You said:\n{first}\nChatGPT said:\nSQL Phase 1\n1. Intro\nInterviewer: What is X?\nAnswer: X is Y.\nYou said:\ngo\nChatGPT said:\nRemaining\nGROUP BY\n{second}\n"
    cfg, turns, _ = build(sample)
    kinds = [t.kind for t in turns]
    assert kinds[0] == "pasted_context" and kinds[-1] == "pasted_context"
    assert all(k == "normal" for k in kinds[1:-1])
    ex = extract(turns, cfg)
    assert ex.remaining_turn_id == turns[-1].id                 # 'remaining' comes from the assistant handoff


def test_stats_ignore_pasted_user_turn():
    cfg, turns, _ = build("You said:\n" + words_block("w", 70) + "\nChatGPT said:\nhello there\nYou said:\ngo\n")
    st = compute_stats(Chat("x", turns), cfg)
    assert st["user_pasted"] == 1 and st["user_real"] == 0