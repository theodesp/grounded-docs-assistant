from types import SimpleNamespace

import pytest

from docs_assistant.answer import Answered, AnswerError, Refused, answer_question
from docs_assistant.ingest import Section
from docs_assistant.model import UNTRUSTED_SENTENCE, ClaudeAnswerModel, build_prompt
from docs_assistant.store import SectionStore
from tests.fakes import FakeAnswerModel, FakeEmbedder

REFUND_VECTOR = [1.0, 0.0]
SHIPPING_VECTOR = [0.0, 1.0]
THRESHOLD = 0.35


@pytest.fixture
def store(tmp_path):
    s = SectionStore(tmp_path / "index")
    s.add_sections("refunds.md", "h1", [Section("refunds.md", "Refunds", 0, "Refunds within 30 days.")], [REFUND_VECTOR])
    s.add_sections("shipping.md", "h2", [Section("shipping.md", "Shipping", 0, "Shipping is free.")], [SHIPPING_VECTOR])
    return s


def question_near(vector, similarity):
    import math

    other = math.sqrt(1 - similarity**2)
    return [vector[0] * similarity + vector[1] * other, vector[1] * similarity - vector[0] * other]


def test_covered_question_is_answered_with_its_citation(store):
    embedder = FakeEmbedder(default=[1.0, 0.0])
    model = FakeAnswerModel(reply="Refunds are allowed within 30 days [1].")

    result = answer_question(store, embedder, model, "refund period?", THRESHOLD)

    assert isinstance(result, Answered)
    assert [hit.citation for hit in result.citations] == ["refunds.md > Refunds"]
    assert result.unknown_sources == []


def test_question_outside_the_documents_is_refused_without_a_model_call(store):
    embedder = FakeEmbedder(default=question_near([1.0, 0.0], 0.1))
    model = FakeAnswerModel()

    result = answer_question(store, embedder, model, "weather?", THRESHOLD)

    assert isinstance(result, Refused)
    assert result.reason == "not_covered"
    assert result.closest
    assert model.calls == []


def test_question_just_above_the_threshold_is_answered(store):
    embedder = FakeEmbedder(default=question_near([1.0, 0.0], 0.36))
    model = FakeAnswerModel()

    result = answer_question(store, embedder, model, "refund-ish?", THRESHOLD)

    assert isinstance(result, Answered)
    assert len(model.calls) == 1


def test_relevant_question_is_refused_when_threshold_is_one(store):
    embedder = FakeEmbedder(default=question_near([1.0, 0.0], 0.9))

    result = answer_question(store, embedder, FakeAnswerModel(), "refund period?", 1.0)

    assert isinstance(result, Refused)


def test_empty_index_is_refused_without_a_model_call(tmp_path):
    empty = SectionStore(tmp_path / "empty")
    model = FakeAnswerModel()

    result = answer_question(empty, FakeEmbedder(), model, "anything", THRESHOLD)

    assert isinstance(result, Refused)
    assert result.reason == "empty_index"
    assert model.calls == []


def test_citations_follow_only_the_labels_the_model_used(tmp_path):
    s = SectionStore(tmp_path / "index")
    s.add_sections("a.md", "h0", [Section("a.md", "H", 0, "text a")], [[1.0, 0.0]])
    s.add_sections("b.md", "h1", [Section("b.md", "H", 0, "text b")], [[0.9, 0.1]])
    s.add_sections("c.md", "h2", [Section("c.md", "H", 0, "text c")], [[0.8, 0.2]])
    model = FakeAnswerModel(reply="Only the second source says so [2].")

    result = answer_question(s, FakeEmbedder(default=[1.0, 0.0]), model, "q", THRESHOLD, top_k=3)

    assert [h.file for _, h in model.calls[0][1]] == ["a.md", "b.md", "c.md"]
    assert [h.file for h in result.citations] == ["b.md"]


def test_unknown_label_is_marked_and_not_cited(store):
    model = FakeAnswerModel(reply="Refunds are 30 days [1][9].")

    result = answer_question(store, FakeEmbedder(default=[1.0, 0.0]), model, "q", THRESHOLD)

    assert result.unknown_sources == ["[9]"]
    assert [h.file for h in result.citations] == ["refunds.md"]


def test_answer_with_no_retrieved_label_is_a_refusal_that_keeps_the_reply(store):
    model = FakeAnswerModel(reply="The sections do not say.")

    result = answer_question(store, FakeEmbedder(default=[1.0, 0.0]), model, "pets?", THRESHOLD)

    assert isinstance(result, Refused)
    assert result.reason == "no_source"
    assert result.reply == "The sections do not say."
    assert result.closest


def test_model_failure_gives_an_error_and_no_answer(store):
    model = FakeAnswerModel(error=RuntimeError("fake outage"))

    with pytest.raises(AnswerError):
        answer_question(store, FakeEmbedder(default=[1.0, 0.0]), model, "q", THRESHOLD)


@pytest.mark.parametrize("reply", ["", "   \n"])
def test_empty_reply_is_an_error(store, reply):
    with pytest.raises(AnswerError, match="empty reply"):
        answer_question(store, FakeEmbedder(default=[1.0, 0.0]), FakeAnswerModel(reply=reply), "q", THRESHOLD)


def test_model_sees_only_the_retrieved_sections_and_question(store):
    model = FakeAnswerModel(reply="Refunds [1].")

    answer_question(store, FakeEmbedder(default=[1.0, 0.0]), model, "refund?", THRESHOLD, top_k=1)

    question, labelled = model.calls[0]
    assert question == "refund?"
    assert [(number, hit.file) for number, hit in labelled] == [(1, "refunds.md")]


class StubClient:
    def __init__(self, text="Refunds [1].", stop_reason="end_turn"):
        self.requests = []
        self.messages = self
        self._text = text
        self._stop = stop_reason

    def create(self, **kwargs):
        self.requests.append(kwargs)
        return SimpleNamespace(stop_reason=self._stop, content=[SimpleNamespace(type="text", text=self._text)])


def test_prompt_states_the_grounding_rule_and_the_untrusted_text_rule():
    system, _user = build_prompt("q", [], token_factory=lambda: "t")

    assert "Answer only from the numbered sections" in system
    assert UNTRUSTED_SENTENCE in system


def test_claude_adapter_sends_sections_between_boundaries():
    from docs_assistant.retrieve import Hit

    client = StubClient()
    hit = Hit("id1", "refunds.md", "Refunds", None, "Refunds within 30 days.", 0.9)

    reply = ClaudeAnswerModel(client, "fake-model").answer("refund?", [(1, hit)])

    request = client.requests[0]
    assert reply == "Refunds [1]."
    assert request["model"] == "fake-model"
    assert "Refunds within 30 days." in request["messages"][0]["content"]
    assert "=====DOC-" in request["messages"][0]["content"]


def test_claude_adapter_refuses_a_cut_off_answer():
    from docs_assistant.model import AnswerModelError
    from docs_assistant.retrieve import Hit

    hit = Hit("id1", "a.md", "", None, "text", 0.9)

    with pytest.raises(AnswerModelError, match="length limit"):
        ClaudeAnswerModel(StubClient(stop_reason="max_tokens"), "m").answer("q", [(1, hit)])
