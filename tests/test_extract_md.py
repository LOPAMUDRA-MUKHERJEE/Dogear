from dogear.config import load_config
from dogear.extract_md import extract_md
from dogear.models import Turn

LESSON = """# SQL Phase 4 — JOINS ★★★★★

Intro text.

---

# 1. `SELECT` + `FROM`

### Interviewer: What does this query do?

```sql
SELECT name, salary
# not a heading
FROM employees;
```

**Answer:**

It retrieves the `name` and `salary` columns from the `employees` table.

Suppose:

| id | name |
|---|---|
| 1 | Lopa |

# 2. Database vs DBMS

### Interviewer: “What's the difference between a database and a DBMS?”

| Database | DBMS |
|---|---|
| Data itself | Software |

The house contains things.

---

# 3. Is SQL the same as MySQL?

### Interviewer:

> “Is SQL and MySQL the same thing?”

**No.**

SQL is the language.

---

# 4. A Very Important SQL Trap: `=`

SQL uses a single equals sign.

```sql
WHERE a = 1
```

# 5. Interview Traps You Should Know Already

### Trap 1

Never compare NULL with =.

### Trap 2

COUNT(*) counts all rows.

# Interview Questions

### Q: What is `WHERE`?

It filters rows.

### Q: What is `ORDER BY`?

It sorts rows.

# Check Yourself

### Question 1

Find employees earning more than 60000.

### Question 2

Count employees per department.

### Answers

Some answers here.

# 6. Now the Important Difference

### Interviewer:

What is HAVING?

```sql
SELECT 1;
```
"""


def run(text, kind="normal", speaker="assistant"):
    cfg = load_config()
    return extract_md([Turn(id=1, speaker=speaker, text=text, kind=kind)], cfg)


def qa_by_start(ex, start):
    return next(qa for s in ex.sections for qa in s.qas if qa.question.startswith(start))


def test_sections_ignore_hash_lines_inside_fences_and_strip_markup():
    ex = run(LESSON)
    titles = [s.title for s in ex.sections]
    assert "SQL Phase 4 — JOINS" in titles and "1. SELECT + FROM" in titles
    assert not any("not a heading" in t for t in titles)


def test_phase_stars_reach_every_section_of_the_turn():
    ex = run(LESSON)
    assert all(s.stars == 5 for s in ex.sections)


def test_labeled_answer_is_first_paragraph():
    qa = qa_by_start(run(LESSON), "What does this query do?")
    assert qa.kind == "labeled"
    assert "SELECT name, salary" in qa.question
    assert qa.answer == "It retrieves the `name` and `salary` columns from the `employees` table."


def test_unlabeled_answer_runs_to_the_rule():
    qa = qa_by_start(run(LESSON), "What's the difference")
    assert qa.kind == "unlabeled"
    assert qa.question == "What's the difference between a database and a DBMS?"
    assert "| Data itself | Software |" in qa.answer and qa.answer.endswith("The house contains things.")
    assert not any(l.strip() == "---" for l in qa.answer.splitlines())


def test_blockquote_question_on_next_line():
    qa = qa_by_start(run(LESSON), "Is SQL and MySQL")
    assert qa.question == "Is SQL and MySQL the same thing?"
    assert qa.answer == "**No.**\n\nSQL is the language."


def test_q_colon_blocks_end_at_next_question_or_h1():
    ex = run(LESSON)
    assert qa_by_start(ex, "What is `WHERE`?").answer == "It filters rows."
    assert qa_by_start(ex, "What is `ORDER BY`?").answer == "It sorts rows."


def test_practice_blocks_are_kept_but_not_paired():
    ex = run(LESSON)
    q1 = qa_by_start(ex, "Find employees")
    q2 = qa_by_start(ex, "Count employees")
    assert q1.kind == q2.kind == "practice" and q1.answer == "" and q2.answer == ""
    assert "Some answers here" not in q2.question
    assert ex.orphan_questions == 0


def test_question_with_empty_inline_text_takes_first_paragraph():
    qa = qa_by_start(run(LESSON), "What is HAVING?")
    assert qa.question == "What is HAVING?" and "SELECT 1;" in qa.answer


def test_traps_container_is_skipped_subtraps_kept():
    ex = run(LESSON)
    got = [(s.title, t.title, t.body) for s in ex.sections for t in s.traps]
    assert got[0][1] == "4. A Very Important SQL Trap: ="
    assert [g[1] for g in got] == ["4. A Very Important SQL Trap: =", "Trap 1", "Trap 2"]
    assert got[1][0].startswith("5. Interview Traps") and got[1][2] == "Never compare NULL with =."
    assert got[2][2] == "COUNT(*) counts all rows."


def test_inline_stars_and_rating_lines():
    text = """# A topic

This is a **★★★★★ interview topic**.

# B topic

Plain text.

# C ratings

★★☆☆☆ CROSS JOIN
★★★★★ INNER JOIN
"""
    ex = run(text)
    stars = {s.title: s.stars for s in ex.sections}
    assert stars == {"A topic": 5, "B topic": 0, "C ratings": 0}
    assert ex.rated_topics == {"CROSS JOIN": 2, "INNER JOIN": 5}


def test_remaining_phases_come_from_the_pasted_handoff_and_pasted_turns_are_skipped():
    handoff = """# 7. SQL THEORY ROADMAP

# 10. REMAINING SQL THEORY

## PHASE 5 — FINISH SUBQUERIES

text

# 11. PHASE 6 — NULL / CASE / DISTINCT

# 13. PHASE 8 — NORMALIZATION ★★★★

# 19. IMPORTANT SQL THEORY PRINCIPLE

# 20. PHASE 9 — INDEXING ★★★★★
"""
    cfg = load_config()
    turns = [Turn(id=1, speaker="assistant", text=handoff, kind="pasted_context"),
             Turn(id=2, speaker="assistant", text="# 1. Intro\n\n### Q: What is X?\n\nX is Y.\n")]
    ex = extract_md(turns, cfg)
    assert ex.remaining_turn_id == 1
    assert ex.remaining == [("Remaining phases", ["PHASE 5 — FINISH SUBQUERIES",
                                                 "PHASE 6 — NULL / CASE / DISTINCT",
                                                 "★★★★ PHASE 8 — NORMALIZATION"])]
    assert not any("PHASE" in k for k in ex.rated_topics)      # roadmap phases are not topics
    assert all(s.turn_id == 2 for s in ex.sections)
    


def test_remaining_list_survives_a_level2_subheading():
    handoff = """# 10. REMAINING SQL THEORY

## PHASE 5 — FINISH SUBQUERIES

# 11. PHASE 6 — NULL / CASE / DISTINCT

## NULL

# 12. PHASE 7 — SUBQUERIES

# 19. IMPORTANT SQL THEORY PRINCIPLE

# 20. PHASE 9 — INDEXING ★★★★★
"""
    cfg = load_config()
    turns = [Turn(id=1, speaker="assistant", text=handoff, kind="pasted_context")]
    ex = extract_md(turns, cfg)
    assert ex.remaining == [("Remaining phases", ["PHASE 5 — FINISH SUBQUERIES",
                                                 "PHASE 6 — NULL / CASE / DISTINCT",
                                                 "PHASE 7 — SUBQUERIES"])]


def test_section_rating_from_table_beats_phase_rating():
    text = """# SQL Phase 4 — JOINS ★★★★★

# 1. INNER JOIN

Text.

# 2. RIGHT JOIN

Text.

# 3. What is a JOIN?

Text.

# 4. Ratings

★★★★★ INNER JOIN
★★★☆☆ RIGHT JOIN
"""
    stars = {s.title: s.stars for s in run(text).sections}
    assert stars["1. INNER JOIN"] == 5
    assert stars["2. RIGHT JOIN"] == 3                 # the table, not the phase heading
    assert stars["3. What is a JOIN?"] == 5            # no table entry: falls back to the phase


def test_blockquote_answer_loses_its_quote_marks():
    text = """# 1. Finally

### Interviewer: What is finally?

**Answer:**

> `finally` is a block that always runs.

Extra.
"""
    qa = qa_by_start(run(text), "What is finally?")
    assert qa.answer == "`finally` is a block that always runs."
    


def test_trap_body_stops_at_rule_and_never_cuts_a_code_fence():
    lines = "\n".join(f"line {i}" for i in range(58))
    text = f"""# 1. Topic

### Trap 1

{lines}

```java
a();
b();
c();
```

after the fence

---

# 2. Next
"""
    ex = run(text)
    body = ex.sections[0].traps[0].body
    assert body.count("```") % 2 == 0                  # the fence is whole
    assert "after the fence" not in body               # cut after the fence closed
    assert "cut at the line limit" in body
    short = run("# 1. T\n\n### Trap 1\n\nText.\n\n---\n\nOutside.\n")
    assert short.sections[0].traps[0].body == "Text."  # the rule ends it, no trailing ---


def test_inherited_phase_stars_are_marked():
    text = """# SQL Phase 4 — JOINS ★★★★★

# 1. INNER JOIN

Text.

# 2. Misc

Text.

# 3. Ratings

★★★★★ INNER JOIN
"""
    secs = {s.title: s for s in run(text).sections}
    assert secs["1. INNER JOIN"].inherited is False and secs["1. INNER JOIN"].stars == 5
    assert secs["2. Misc"].inherited is True and secs["2. Misc"].stars == 5
    
    


def test_answer_cut_never_leaves_a_code_fence_open():
    body = "\n".join(f"line {i}" for i in range(27))
    text = f"""# 1. T

### Q: What is X?

{body}

```text
a
b
c
d
e
```

after

# 2. Next
"""
    qa = qa_by_start(run(text), "What is X?")
    assert qa.truncated
    assert qa.answer.count("```") % 2 == 0
    assert "after" not in qa.answer
    
    
ANSWERS = """# Check Yourself

### Question 1

What does this return?

### Question 2

What does this return, sorted?

### Question 3

Why are both rows there?

### Answers

**1**

```text
Riya
Rohit
```

**2**

```text
Ananya  70000
Lopa    75000
```

Wait—this is exactly why tracing matters: that ordering is wrong if written that way.
Correct result:

```text
Lopa    75000
Ananya  70000
```

**3**

```text
Riya
Ananya
```

Because `BETWEEN` includes 70000 and 80000.

**9**

```text
orphan
```

---

## Next: Aggregation

Text.
"""


def test_practice_answers_pair_by_number_and_a_correction_keeps_only_the_fix():
    ex = run(ANSWERS)
    q1 = qa_by_start(ex, "What does this return?")
    q2 = qa_by_start(ex, "What does this return, sorted?")
    q3 = qa_by_start(ex, "Why are both rows")
    assert (q1.number, q2.number, q3.number) == (1, 2, 3)
    assert q1.kind == "practice" and q1.answer == "```text\nRiya\nRohit\n```" and not q1.corrected
    assert q2.corrected and q2.answer == "```text\nLopa    75000\nAnanya  70000\n```"
    assert "Wait" not in q2.answer
    assert not q3.corrected and q3.answer.endswith("Because `BETWEEN` includes 70000 and 80000.")
    assert ex.unpaired_answers == [(1, 9)]              # entry 9 has no question; kept in the report
    assert "Next: Aggregation" not in q3.answer         # the rule ends the block


def test_bold_number_lines_outside_an_answers_block_are_not_entries():
    ex = run("# T\n\n### Question 1\n\nFind X.\n\n**1**\n\nplain\n")
    assert qa_by_start(ex, "Find X.").answer == "" and ex.unpaired_answers == []