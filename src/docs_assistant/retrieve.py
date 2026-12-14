from dataclasses import dataclass
from typing import Protocol

from docs_assistant.store import SectionStore


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class Hit:
    section_id: str
    file: str
    heading_path: str
    page: int | None
    text: str
    similarity: float

    @property
    def citation(self) -> str:
        if self.page is not None:
            return f"{self.file}, page {self.page}"
        if self.heading_path:
            return f"{self.file} > {self.heading_path}"
        return self.file


def retrieve(store: SectionStore, embedder: Embedder, question: str, top_k: int = 4) -> list[Hit]:
    vector = embedder.embed([question])[0]
    return [
        Hit(
            section_id=row["section_id"],
            file=row["file"],
            heading_path=row["heading_path"],
            page=row["page"],
            text=row["text"],
            similarity=row["similarity"],
        )
        for row in store.query(vector, top_k)
    ]
