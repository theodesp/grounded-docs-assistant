import re
from dataclasses import dataclass

from docs_assistant.model import AnswerModel
from docs_assistant.retrieve import Embedder, Hit, retrieve
from docs_assistant.store import SectionStore

TOP_K = 4


class AnswerError(Exception):
    pass


@dataclass(frozen=True)
class Answered:
    text: str
    citations: list[Hit]
    unknown_sources: list[str]
    threshold: float


@dataclass(frozen=True)
class Refused:
    reason: str
    closest: list[Hit]
    threshold: float
    reply: str | None = None


def answer_question(
    store: SectionStore,
    embedder: Embedder,
    model: AnswerModel,
    question: str,
    threshold: float,
    top_k: int = TOP_K,
) -> Answered | Refused:
    hits = retrieve(store, embedder, question, top_k)
    if not hits:
        return Refused("empty_index", [], threshold)
    if hits[0].similarity < threshold:
        return Refused("not_covered", hits, threshold)
    labelled = list(enumerate(hits, start=1))
    try:
        text = model.answer(question, labelled)
    except AnswerError:
        raise
    except Exception as error:
        raise AnswerError(f"the model call failed: {error}") from error
    if not text or not text.strip():
        raise AnswerError("the model returned an empty reply")
    labels = list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d+)\]", text)))
    valid = {number for number, _ in labelled}
    used = [n for n in labels if n in valid]
    unknown = [f"[{n}]" for n in labels if n not in valid]
    if not used:
        return Refused("no_source", hits, threshold, reply=text.strip())
    citations = [labelled[n - 1][1] for n in used]
    return Answered(text.strip(), citations, unknown, threshold)
