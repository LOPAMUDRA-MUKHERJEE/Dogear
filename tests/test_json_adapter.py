from dogear.adapters.json_adapter import conversation_to_chat


def node(i, parent, role, text, children=(), hidden=False):
    return {
        "id": i, "parent": parent, "children": list(children),
        "message": {
            "author": {"role": role},
            "metadata": {"is_visually_hidden_from_conversation": hidden},
            "content": {"content_type": "text", "parts": [text]},
        },
    }


def test_follows_current_node_not_the_dead_branch():
    conv = {"title": "t", "current_node": "d", "mapping": {
        "root": {"id": "root", "parent": None, "children": ["a"], "message": None},
        "a": node("a", "root", "user", "hello there", ["b", "c"]),
        "b": node("b", "a", "assistant", "old answer", []),
        "c": node("c", "a", "assistant", "new answer", ["d"]),
        "d": node("d", "c", "user", "go"),
    }}
    chat = conversation_to_chat(conv)
    assert [t.text for t in chat.turns] == ["hello there", "new answer", "go"]


def test_skips_system_and_hidden_and_merges_same_speaker():
    conv = {"title": "t", "current_node": "h", "mapping": {
        "root": {"id": "root", "parent": None, "children": ["s"], "message": None},
        "s": node("s", "root", "system", "sys", ["u"]),
        "u": node("u", "s", "user", "hi", ["a1"]),
        "a1": node("a1", "u", "assistant", "one", ["a2"]),
        "a2": node("a2", "a1", "assistant", "two", ["h"]),
        "h": node("h", "a2", "assistant", "secret", [], hidden=True),
    }}
    chat = conversation_to_chat(conv)
    assert [(t.speaker, t.text) for t in chat.turns] == [("user", "hi"), ("assistant", "one\n\ntwo")]