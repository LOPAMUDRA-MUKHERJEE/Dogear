from dogear.cleanup import clean_chat
from dogear.config import load_config
from dogear.handoff import tag_handoffs
from dogear.models import Chat, Turn

DOC = 'Here you go.\n\n:::writing{variant="document" id="1"}\n# MASTER CONTEXT\n\nText.\n:::\n'
PLAIN = "# 1. Lesson\n\nSome text."


def run(rows):
    turns = [Turn(id=i, speaker=s, text=x) for i, (s, x) in enumerate(rows, 1)]
    chat = Chat(source="t", turns=turns)
    clean_chat(chat)                      # same order as the CLI: cleanup first, then handoff detection
    tag_handoffs(chat.turns, load_config())
    return chat.turns


def test_last_turn_written_as_a_document_block_is_flagged():
    turns = run([("user", "go"), ("assistant", PLAIN), ("user", "give me the context"), ("assistant", DOC)])
    assert turns[3].kind == "pasted_context" and "document block" in turns[3].reason
    assert turns[1].kind == "normal"


def test_document_block_in_the_middle_of_a_chat_is_not_flagged():
    turns = run([("user", "go"), ("assistant", DOC), ("user", "go"), ("assistant", PLAIN)])
    assert turns[1].kind == "normal" and turns[3].kind == "normal"


def test_last_turn_without_a_document_block_is_not_flagged():
    turns = run([("user", "go"), ("assistant", PLAIN)])
    assert turns[1].kind == "normal"