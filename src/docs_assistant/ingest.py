import hashlib
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pypdf import PdfReader

SECTION_LIMIT = 4000
SUPPORTED_SUFFIXES = {".txt", ".md", ".pdf"}
_HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


class ReadError(Exception):
    pass


class NoTextError(ReadError):
    pass


@dataclass(frozen=True)
class Section:
    file: str
    heading_path: str
    occurrence: int
    text: str
    page: int | None = None

    @property
    def section_id(self) -> str:
        raw = f"{self.file}\x1f{self.heading_path}\x1f{self.occurrence}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @property
    def citation(self) -> str:
        if self.page is not None:
            return f"{self.file}, page {self.page}"
        if self.heading_path:
            return f"{self.file} > {self.heading_path}"
        return self.file


class Store(Protocol):
    def bind_folder(self, folder: str) -> None: ...
    def file_state(self, file: str) -> tuple[set[str], set[str]]: ...
    def add_sections(self, file: str, file_hash: str, sections: list[Section], vectors: list[list[float]]) -> None: ...
    def delete_sections_except(self, file: str, keep_ids: set[str]) -> None: ...
    def remove_file(self, file: str) -> None: ...
    def indexed_files(self) -> set[str]: ...


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass
class IngestReport:
    indexed: list[str]
    unchanged: list[str]
    skipped: list[tuple[str, str]]
    failed: list[tuple[str, str]]
    removed: list[str]


def split_long(text: str, limit: int = SECTION_LIMIT) -> list[str]:
    if len(text) <= limit:
        return [text]
    pieces: list[str] = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        while len(paragraph) > limit:
            pieces.append(paragraph[:limit])
            paragraph = paragraph[limit:]
        if paragraph:
            pieces.append(paragraph)
    parts: list[str] = []
    current = ""
    for piece in pieces:
        candidate = piece if not current else f"{current}\n\n{piece}"
        if len(candidate) <= limit:
            current = candidate
        else:
            parts.append(current)
            current = piece
    if current:
        parts.append(current)
    return parts


def markdown_sections(text: str) -> list[tuple[str, str]]:
    result: list[tuple[str, str]] = []
    stack: list[tuple[int, str]] = []
    path = ""
    body: list[str] = []

    def flush() -> None:
        content = "\n".join(body).strip()
        if content:
            result.append((path, content))

    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            body.append(line)
            continue
        match = None if in_fence else _HEADING.match(line)
        if match:
            flush()
            body = []
            level = len(match.group(1))
            title = match.group(2).strip()
            stack = [(lvl, name) for lvl, name in stack if lvl < level] + [(level, title)]
            path = " > ".join(name for _, name in stack)
        else:
            body.append(line)
    flush()
    return result


def _number(file: str, groups: Sequence[tuple[str, int | None, str]]) -> list[Section]:
    counts: dict[str, int] = {}
    sections: list[Section] = []
    for heading_path, page, body in groups:
        for part in split_long(body):
            occurrence = counts.get(heading_path, 0)
            counts[heading_path] = occurrence + 1
            sections.append(Section(file, heading_path, occurrence, part, page))
    return sections


def read_document(root: Path, path: Path) -> list[Section]:
    file = path.relative_to(root).as_posix()
    if path.suffix.lower() == ".pdf":
        return _pdf_sections(file, path)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (UnicodeDecodeError, OSError) as error:
        raise ReadError(f"cannot read as text: {error}") from error
    if path.suffix.lower() == ".md":
        groups = [(heading, None, body) for heading, body in markdown_sections(text)]
    else:
        groups = [("", None, text.strip())] if text.strip() else []
    return _number(file, groups)


def _pdf_sections(file: str, path: Path) -> list[Section]:
    try:
        reader = PdfReader(str(path))
        pages = [(number, (page.extract_text() or "").strip()) for number, page in enumerate(reader.pages, 1)]
    except Exception as error:
        raise ReadError(f"cannot read PDF: {error}") from error
    groups = [(f"page {number}", number, text) for number, text in pages if text]
    if not groups:
        raise NoTextError("no extractable text")
    return _number(file, groups)


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ingest_folder(root: Path, store: Store, embedder: Embedder) -> IngestReport:
    store.bind_folder(str(root.resolve()))
    report = IngestReport(indexed=[], unchanged=[], skipped=[], failed=[], removed=[])
    seen: set[str] = set()
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        file = path.relative_to(root).as_posix()
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            report.skipped.append((file, "unsupported file type"))
            continue
        seen.add(file)
        try:
            sections = read_document(root, path)
        except NoTextError as error:
            store.remove_file(file)
            report.failed.append((file, str(error)))
            continue
        except ReadError as error:
            store.remove_file(file)
            report.failed.append((file, str(error)))
            continue
        if not sections:
            store.remove_file(file)
            report.skipped.append((file, "no text"))
            continue
        current_hash = file_hash(path)
        hashes, ids = store.file_state(file)
        new_ids = {section.section_id for section in sections}
        if hashes == {current_hash} and ids == new_ids:
            report.unchanged.append(file)
            continue
        vectors = embedder.embed([section.text for section in sections]) if sections else []
        store.add_sections(file, current_hash, sections, vectors)
        store.delete_sections_except(file, new_ids)
        report.indexed.append(file)
    for file in sorted(store.indexed_files() - seen):
        store.remove_file(file)
        report.removed.append(file)
    return report
