import math

import pytest

from docs_assistant.config import DEFAULT_THRESHOLD, ConfigError, load_config
from docs_assistant.ingest import Section
from docs_assistant.retrieve import retrieve
from docs_assistant.store import SectionStore
from tests.fakes import FakeEmbedder


@pytest.fixture
def store(tmp_path):
    return SectionStore(tmp_path / "index")


def test_store_uses_cosine_space(store):
    assert store.space() == "cosine"


def test_stored_sections_are_found_by_vector(store):
    refunds = Section("a.md", "Refunds", 0, "Refunds are allowed within 30 days.")
    shipping = Section("b.md", "Shipping", 0, "Shipping is free.")
    store.add_sections("a.md", "h1", [refunds], [[1.0, 0.0]])
    store.add_sections("b.md", "h2", [shipping], [[0.0, 1.0]])

    hits = retrieve(store, FakeEmbedder(default=[0.9, 0.1]), "refund question", top_k=1)

    assert len(hits) == 1
    assert hits[0].file == "a.md"
    assert hits[0].citation == "a.md > Refunds"


def test_empty_index_returns_no_hits(store):
    assert retrieve(store, FakeEmbedder(), "anything") == []


def test_distance_of_0_7_gives_similarity_of_0_3(store):
    store.add_sections("a.md", "h1", [Section("a.md", "R", 0, "text")], [[1.0, 0.0]])
    query_x = 0.3
    query_y = math.sqrt(1 - query_x**2)

    hits = retrieve(store, FakeEmbedder(default=[query_x, query_y]), "q", top_k=1)

    assert hits[0].similarity == pytest.approx(0.3, abs=1e-6)


def test_default_threshold_is_used_when_none_is_set():
    assert load_config({}).threshold == DEFAULT_THRESHOLD == 0.35


def test_threshold_can_be_set_from_the_environment():
    assert load_config({"DOCS_ASSISTANT_THRESHOLD": "0.5"}).threshold == 0.5


@pytest.mark.parametrize("value", ["1.5", "-0.1", "lots"])
def test_out_of_range_or_non_numeric_threshold_is_refused(value):
    with pytest.raises(ConfigError, match="DOCS_ASSISTANT_THRESHOLD"):
        load_config({"DOCS_ASSISTANT_THRESHOLD": value})
