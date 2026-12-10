"""Plain data containers. Every later module only sees these, never a file type."""
from dataclasses import dataclass, field


@dataclass
class Turn:
    id: int                 # 1-based, in order of appearance
    speaker: str            # "user" or "assistant"
    text: str
    kind: str = "normal"    # "normal" or "pasted_context"
    reason: str = ""        # why it was flagged as pasted_context
    doc_block: bool = False # the turn was written as a ':::writing' document block

    @property
    def words(self) -> int:
        return len(self.text.split())


@dataclass
class Chat:
    source: str
    turns: list
    info: dict = field(default_factory=dict)   # reader diagnostics (pages, lines removed...)


@dataclass
class QA:
    turn_id: int
    question: str
    answer: str
    truncated: bool = False
    kind: str = "labeled"   # "labeled", "unlabeled" (answer = text after the question), "practice"
    number: int = 0         # "Question 3" -> 3 (practice blocks only)
    corrected: bool = False # the answer entry printed a wrong result first, then fixed it


@dataclass
class Trap:
    turn_id: int
    title: str
    body: str


@dataclass
class Section:
    turn_id: int
    title: str
    stars: int = 0
    inherited: bool = False     # True when the stars only come from the turn's "Phase N" heading
    qas: list = field(default_factory=list)
    traps: list = field(default_factory=list)


@dataclass
class Extraction:
    sections: list
    rated_topics: dict          # topic title -> stars
    remaining: list             # [(heading line, [lines under it])]
    remaining_turn_id: int | None
    orphan_questions: int       # question lines never followed by an answer line
    unpaired_answers: list = field(default_factory=list)   # [(turn_id, number)] answers with no question
