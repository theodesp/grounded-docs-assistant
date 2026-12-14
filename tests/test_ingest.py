import socket

import pytest

from docs_assistant.ingest import (
    SECTION_LIMIT,
    Section,
    ingest_folder,
    markdown_sections,
    read_document,
    split_long,
)
from docs_assistant.store import IndexBoundError, SectionStore
from tests.fakes import FakeEmbedder, write_docs
from tests.pdfs import blank_pdf, make_pdf


@pytest.fixture
def store(tmp_path):
    return SectionStore(tmp_path / "index")


@pytest.fixture
def docs(tmp_path):
    return tmp_path / "docs"


def run(docs, store):
    return ingest_folder(docs, store, FakeEmbedder())


def test_supported_files_are_indexed(docs, store):
    write_docs(docs, {"a.txt": "Plain text.", "b.md": "# Title\n\nMarkdown.", "c.pdf": "x"})
    (docs / "c.pdf").write_bytes(make_pdf(["Hello PDF"]))

    report = run(docs, store)

    assert sorted(report.indexed) == ["a.txt", "b.md", "c.pdf"]
    assert store.indexed_files() == {"a.txt", "b.md", "c.pdf"}


def test_unsupported_files_are_skipped_and_named(docs, store):
    write_docs(docs, {"notes.docx": "binary-ish", "a.txt": "Text."})

    report = run(docs, store)

    assert ("notes.docx", "unsupported file type") in report.skipped
    assert "notes.docx" not in store.indexed_files()


def test_pdf_without_text_is_skipped_with_reason(docs, store):
    (docs).mkdir()
    (docs / "scan.pdf").write_bytes(blank_pdf())

    report = run(docs, store)

    assert [name for name, _ in report.failed] == ["scan.pdf"]
    assert "no extractable text" in report.failed[0][1]


def test_pdf_is_split_by_page(docs, store):
    docs.mkdir()
    (docs / "three.pdf").write_bytes(make_pdf(["Page one text", "Page two text", "Page three text"]))

    sections = read_document(docs, docs / "three.pdf")

    assert [s.page for s in sections] == [1, 2, 3]
    assert sections[0].citation == "three.pdf, page 1"
    assert "Page two text" in sections[1].text


def test_markdown_headings_define_sections_with_paths(docs):
    text = "# Refunds\n\nWithin 30 days.\n\n## Exceptions\n\nGift cards are final.\n"

    sections = markdown_sections(text)

    assert sections == [("Refunds", "Within 30 days."), ("Refunds > Exceptions", "Gift cards are final.")]


def test_text_before_the_first_heading_is_its_own_section(docs):
    write_docs(docs, {"doc.md": "Intro text.\n\n# Refunds\n\nBody."})

    sections = read_document(docs, docs / "doc.md")

    assert sections[0].heading_path == ""
    assert sections[0].text == "Intro text."
    assert sections[1].heading_path == "Refunds"


def test_plain_text_without_headings_is_one_section(docs):
    write_docs(docs, {"a.txt": "Just some text.\n# not a heading"})

    sections = read_document(docs, docs / "a.txt")

    assert len(sections) == 1
    assert sections[0].citation == "a.txt"


def test_long_text_without_headings_is_split_within_the_limit(docs):
    paragraphs = "\n\n".join(f"Paragraph {i}. " + "word " * 300 for i in range(12))
    write_docs(docs, {"long.txt": paragraphs})

    sections = read_document(docs, docs / "long.txt")

    assert len(sections) > 1
    assert all(len(s.text) <= SECTION_LIMIT for s in sections)
    assert len({s.section_id for s in sections}) == len(sections)


def test_split_long_breaks_a_huge_paragraph_into_limit_sized_parts():
    parts = split_long("x" * (SECTION_LIMIT * 2 + 10))

    assert len(parts) == 3
    assert all(len(p) <= SECTION_LIMIT for p in parts)


def test_duplicate_headings_keep_separate_sections(docs):
    text = "# Refunds\n\n## Notes\n\nFirst.\n\n## Notes\n\nSecond.\n"
    write_docs(docs, {"doc.md": text})

    sections = read_document(docs, docs / "doc.md")

    notes = [s for s in sections if s.heading_path == "Refunds > Notes"]
    assert [s.text for s in notes] == ["First.", "Second."]
    assert len({s.section_id for s in notes}) == 2


def test_rerunning_on_an_unchanged_folder_adds_nothing(docs, store):
    write_docs(docs, {"a.md": "# A\n\nText one.\n\n## B\n\nText two.\n"})
    first = run(docs, store)
    count = store.count()

    second = run(docs, store)

    assert first.indexed == ["a.md"]
    assert second.unchanged == ["a.md"]
    assert store.count() == count


def test_edited_file_replaces_its_sections(docs, store):
    write_docs(docs, {"a.md": "# A\n\nOld text.\n"})
    run(docs, store)
    write_docs(docs, {"a.md": "# A\n\nNew text.\n"})

    report = run(docs, store)

    assert report.indexed == ["a.md"]
    assert store.count() == 1
    assert store.query([1.0, 0.0], 5)[0]["text"] == "New text."


def test_deleted_file_is_removed_from_the_index(docs, store):
    write_docs(docs, {"a.md": "# A\n\nText.\n", "b.md": "# B\n\nOther.\n"})
    run(docs, store)
    (docs / "b.md").unlink()

    report = run(docs, store)

    assert report.removed == ["b.md"]
    assert store.indexed_files() == {"a.md"}


def test_corrupt_pdf_is_reported_and_others_continue(docs, store):
    write_docs(docs, {"good.txt": "Good text."})
    (docs / "bad.pdf").write_bytes(b"not a pdf at all")

    report = run(docs, store)

    assert report.indexed == ["good.txt"]
    assert [name for name, _ in report.failed] == ["bad.pdf"]
    assert report.failed[0][1]


def test_previously_indexed_file_that_now_fails_loses_its_sections(docs, store):
    (docs).mkdir()
    (docs / "report.pdf").write_bytes(make_pdf(["Original text"]))
    run(docs, store)
    assert "report.pdf" in store.indexed_files()
    (docs / "report.pdf").write_bytes(b"corrupt")

    report = run(docs, store)

    assert "report.pdf" not in store.indexed_files()
    assert [name for name, _ in report.failed] == ["report.pdf"]


def test_interrupted_update_is_fixed_by_the_next_run(docs, store):
    write_docs(docs, {"a.md": "# Old\n\nOld text.\n"})
    run(docs, store)
    write_docs(docs, {"a.md": "# New\n\nNew text.\n"})
    new_sections = read_document(docs, docs / "a.md")
    store.add_sections("a.md", "newhash", new_sections, [[1.0, 0.0]] * len(new_sections))
    assert len(store._collection.get(where={"file": "a.md"})["ids"]) == 2

    run(docs, store)

    assert set(store._collection.get(where={"file": "a.md"})["ids"]) == {s.section_id for s in new_sections}


def test_ingestion_makes_no_network_request(docs, store, monkeypatch):
    write_docs(docs, {"a.md": "# A\n\nText.\n", "b.pdf": "x"})
    (docs / "b.pdf").write_bytes(make_pdf(["PDF text"]))

    def refuse(*args, **kwargs):
        raise AssertionError("network access during ingestion")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)

    report = run(docs, store)

    assert sorted(report.indexed) == ["a.md", "b.pdf"]


def test_index_refuses_a_second_folder(tmp_path):
    first = tmp_path / "first"
    second = tmp_path / "second"
    write_docs(first, {"a.md": "# A\n\nFirst folder."})
    write_docs(second, {"a.md": "# A\n\nSecond folder."})
    index = SectionStore(tmp_path / "index")
    ingest_folder(first, index, FakeEmbedder())

    with pytest.raises(IndexBoundError, match="built from"):
        ingest_folder(second, index, FakeEmbedder())

    assert store_texts(index) == ["First folder."]


def test_same_file_name_in_two_indexes_does_not_collide(tmp_path):
    write_docs(tmp_path / "c", {"notes.txt": "Alpha content."})
    write_docs(tmp_path / "d", {"notes.txt": "Beta content."})
    c_index = SectionStore(tmp_path / "idx_c")
    d_index = SectionStore(tmp_path / "idx_d")

    ingest_folder(tmp_path / "c", c_index, FakeEmbedder())
    ingest_folder(tmp_path / "d", d_index, FakeEmbedder())

    assert store_texts(c_index) == ["Alpha content."]
    assert store_texts(d_index) == ["Beta content."]


def store_texts(store):
    return sorted(store._collection.get(include=["documents"])["documents"])


def test_empty_file_is_skipped_with_a_reason_and_not_marked_indexed(docs, store):
    write_docs(docs, {"empty.txt": "   \n"})

    first = run(docs, store)
    second = run(docs, store)

    assert ("empty.txt", "no text") in first.skipped
    assert first.indexed == [] and second.indexed == []


def test_fenced_code_comment_is_not_a_heading():
    text = "# Setup\n\n```bash\n# install deps\npip install x\n```\n\nDone.\n"

    sections = markdown_sections(text)

    assert [heading for heading, _ in sections] == ["Setup"]
    assert "# install deps" in sections[0][1]


def test_byte_order_mark_does_not_hide_the_first_heading(docs):
    (docs).mkdir()
    (docs / "doc.md").write_bytes("﻿# Refunds\n\nText.\n\n## Exceptions\n\nMore.\n".encode())

    sections = read_document(docs, docs / "doc.md")

    assert [s.heading_path for s in sections] == ["Refunds", "Refunds > Exceptions"]


def test_large_ingest_is_written_in_batches(tmp_path):
    store = SectionStore(tmp_path / "index")
    store._batch = 2
    sections = [Section("big.txt", "", i, f"text {i}") for i in range(5)]

    store.add_sections("big.txt", "h", sections, [[1.0, 0.0]] * 5)

    assert store.count() == 5
