import os

import pytest

from docs_assistant.answer import Answered, Refused, answer_question
from docs_assistant.config import DEFAULT_THRESHOLD
from docs_assistant.embedder import LocalEmbedder
from docs_assistant.ingest import Section
from docs_assistant.retrieve import retrieve
from docs_assistant.store import SectionStore

REAL_EMBEDDER = pytest.mark.skipif(
    os.environ.get("DOCS_ASSISTANT_REAL_EMBEDDER") != "1",
    reason="real embedder check; set DOCS_ASSISTANT_REAL_EMBEDDER=1 to run (may download a model once)",
)
REAL_MODEL = pytest.mark.skipif(
    os.environ.get("DOCS_ASSISTANT_REAL_MODEL") != "1" or not os.environ.get("ANTHROPIC_API_KEY"),
    reason="grounding evaluation; set DOCS_ASSISTANT_REAL_MODEL=1 and ANTHROPIC_API_KEY to run",
)

DOCUMENTS = {
    "returns.md": "Items can be returned within 30 days of delivery. The item must be unused and in its box.",
    "shipping.md": "Standard shipping takes three to five working days. Express shipping takes one day.",
    "warranty.md": "Electronics carry a one year warranty against manufacturing faults.",
}
COVERED = [
    ("How long do I have to return an item?", "returns.md"),
    ("How many days does standard shipping take?", "shipping.md"),
    ("How long is the warranty on electronics?", "warranty.md"),
]
UNCOVERED = [
    "What is the weather in Paris tomorrow?",
    "Who won the last football world cup?",
    "How do I bake a sourdough loaf?",
]


@pytest.fixture
def indexed(tmp_path):
    embedder = LocalEmbedder()
    store = SectionStore(tmp_path / "index")
    for name, text in DOCUMENTS.items():
        section = Section(name, "", 0, text)
        store.add_sections(name, "h", [section], embedder.embed([text]))
    return store, embedder


@REAL_EMBEDDER
def test_covered_questions_score_above_the_default_threshold(indexed):
    store, embedder = indexed
    for question, expected_file in COVERED:
        hits = retrieve(store, embedder, question, top_k=1)
        assert hits[0].file == expected_file, question
        assert hits[0].similarity >= DEFAULT_THRESHOLD, (question, hits[0].similarity)


@REAL_EMBEDDER
def test_uncovered_questions_score_below_the_default_threshold(indexed):
    store, embedder = indexed
    for question in UNCOVERED:
        hits = retrieve(store, embedder, question, top_k=1)
        assert hits[0].similarity < DEFAULT_THRESHOLD, (question, hits[0].similarity)


@REAL_EMBEDDER
def test_refusal_happens_for_uncovered_questions_without_a_model(indexed):
    from tests.fakes import FakeAnswerModel

    store, embedder = indexed
    model = FakeAnswerModel()
    for question in UNCOVERED:
        assert isinstance(answer_question(store, embedder, model, question, DEFAULT_THRESHOLD), Refused)
    assert model.calls == []


@REAL_MODEL
def test_grounding_evaluation_with_the_real_model(indexed):
    from anthropic import Anthropic

    from docs_assistant.model import ClaudeAnswerModel

    store, embedder = indexed
    model = ClaudeAnswerModel(Anthropic(), os.environ.get("DOCS_ASSISTANT_MODEL", "claude-sonnet-5-5"))
    for question, expected_file in COVERED:
        result = answer_question(store, embedder, model, question, DEFAULT_THRESHOLD)
        assert isinstance(result, Answered), question
        assert expected_file in [hit.file for hit in result.citations], question
    for question in UNCOVERED:
        result = answer_question(store, embedder, model, question, DEFAULT_THRESHOLD)
        assert isinstance(result, Refused), question
