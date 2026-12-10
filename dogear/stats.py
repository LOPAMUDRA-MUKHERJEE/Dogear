def _snippet(text, n=300):
    one = " ".join(text.split())
    return one if len(one) <= n else one[:n] + "..."


def compute_stats(chat, cfg):
    mw = cfg["stats"]["min_words_real"]
    users = [t for t in chat.turns if t.speaker == "user"]
    asst = [t for t in chat.turns if t.speaker == "assistant"]
    own = [t for t in users if t.kind == "normal"]
    real = [t for t in own if t.words >= mw]
    return {
        "turns": len(chat.turns),
        "user_turns": len(users),
        "assistant_turns": len(asst),
        "pasted_context_turns": sum(1 for t in chat.turns if t.kind == "pasted_context"),
        "user_pasted": len(users) - len(own),
        "user_own": len(own),
        "user_real": len(real),
        "user_short": len(own) - len(real),
        "min_words_real": mw,
        "total_words": sum(t.words for t in chat.turns),
        "real_msgs": [(t.id, t.words, _snippet(t.text)) for t in real],
    }
