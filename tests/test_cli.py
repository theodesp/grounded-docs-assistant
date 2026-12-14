import pytest

from docs_assistant import cli
from tests.fakes import FakeAnswerModel, FakeEmbedder, write_docs


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DOCS_ASSISTANT_INDEX", str(tmp_path / "index"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-fake")
    monkeypatch.delenv("DOCS_ASSISTANT_THRESHOLD", raising=False)
    return tmp_path


def fake_model(monkeypatch, reply="Refunds are allowed within 30 days [1]."):
    model = FakeAnswerModel(reply=reply)

    class Anthropic:
        def __init__(self, api_key):
            self.api_key = api_key

    monkeypatch.setattr(cli, "Anthropic", Anthropic, raising=False)
    monkeypatch.setattr(cli, "ClaudeAnswerModel", lambda client, name: model)
    return model


def test_ingest_then_ask_prints_an_answer_with_sources(env, monkeypatch, capsys):
    docs = write_docs(env / "docs", {"refunds.md": "# Refunds\n\nWithin 30 days."})
    embedder = FakeEmbedder(default=[1.0, 0.0])
    fake_model(monkeypatch)

    assert cli.main(["ingest", str(docs)], embedder=embedder) == 0
    assert cli.main(["ask", "refund period?"], embedder=embedder) == 0

    out = capsys.readouterr().out
    assert "indexed: refunds.md" in out
    assert "Refunds are allowed within 30 days [1]." in out
    assert "refunds.md > Refunds" in out
    assert "(threshold 0.35)" in out


def test_refusal_shows_the_threshold_and_the_closest_matches(env, monkeypatch, capsys):
    docs = write_docs(env / "docs", {"refunds.md": "# Refunds\n\nWithin 30 days."})
    model = fake_model(monkeypatch)
    cli.main(["ingest", str(docs)], embedder=FakeEmbedder(default=[1.0, 0.0]))
    weak = FakeEmbedder(default=[0.3, 0.9539392014169457])

    assert cli.main(["ask", "weather?"], embedder=weak) == 0

    out = capsys.readouterr().out
    assert "do not cover this question" in out
    assert "(threshold 0.35)" in out
    assert "refunds.md > Refunds" in out
    assert model.calls == []


def test_ask_on_empty_index_says_so(env, monkeypatch, capsys):
    fake_model(monkeypatch)

    assert cli.main(["ask", "anything"], embedder=FakeEmbedder()) == 0

    assert "No documents are indexed" in capsys.readouterr().out


def test_missing_api_key_is_a_short_error(env, monkeypatch, capsys):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    docs = write_docs(env / "docs", {"a.md": "# A\n\nText."})
    cli.main(["ingest", str(docs)], embedder=FakeEmbedder())

    assert cli.main(["ask", "q"], embedder=FakeEmbedder()) == 1
    err = capsys.readouterr().err
    assert "ANTHROPIC_API_KEY" in err
    assert "Traceback" not in err


def test_out_of_range_threshold_is_refused_at_startup(env, monkeypatch, capsys):
    monkeypatch.setenv("DOCS_ASSISTANT_THRESHOLD", "2")

    assert cli.main(["ask", "q"], embedder=FakeEmbedder()) == 1
    assert "DOCS_ASSISTANT_THRESHOLD" in capsys.readouterr().err


def test_ingest_of_a_missing_folder_is_a_short_error(env, capsys):
    assert cli.main(["ingest", str(env / "nope")], embedder=FakeEmbedder()) == 1
    assert "not a folder" in capsys.readouterr().err


def test_second_folder_into_the_same_index_is_a_short_error(env, capsys):
    first = write_docs(env / "first", {"a.md": "# A\n\nFirst."})
    second = write_docs(env / "second", {"a.md": "# A\n\nSecond."})
    cli.main(["ingest", str(first)], embedder=FakeEmbedder())

    assert cli.main(["ingest", str(second)], embedder=FakeEmbedder()) == 1
    err = capsys.readouterr().err
    assert "built from" in err
    assert "Traceback" not in err


def test_no_source_reply_is_shown_with_the_closest_matches(env, monkeypatch, capsys):
    docs = write_docs(env / "docs", {"refunds.md": "# Refunds\n\nWithin 30 days."})
    fake_model(monkeypatch, reply="The sections do not say.")
    cli.main(["ingest", str(docs)], embedder=FakeEmbedder(default=[1.0, 0.0]))

    assert cli.main(["ask", "pets?"], embedder=FakeEmbedder(default=[1.0, 0.0])) == 0
    out = capsys.readouterr().out
    assert "did not cite any retrieved section" in out
    assert "The sections do not say." in out
    assert "refunds.md > Refunds" in out
