from tests.fakes import FakeAnswerModel, FakeEmbedder, write_docs


def test_fake_embedder_returns_mapped_or_default_vectors():
    embedder = FakeEmbedder(vectors={"refund": [0.0, 1.0]})

    assert embedder.embed(["refund", "other"]) == [[0.0, 1.0], [1.0, 0.0]]
    assert embedder.calls == [["refund", "other"]]


def test_fake_answer_model_records_input_and_raises_when_asked():
    model = FakeAnswerModel()
    assert model.answer("q", ["s"]) == "Refunds are allowed within 30 days [1]."
    assert model.calls == [("q", ["s"])]

    failing = FakeAnswerModel(error=RuntimeError("fake outage"))
    try:
        failing.answer("q", [])
    except RuntimeError:
        pass
    else:
        raise AssertionError("expected an error")


def test_write_docs_creates_nested_files(tmp_path):
    write_docs(tmp_path, {"policies/refunds.md": "# Refunds\n\nText."})

    assert (tmp_path / "policies" / "refunds.md").read_text() == "# Refunds\n\nText."
