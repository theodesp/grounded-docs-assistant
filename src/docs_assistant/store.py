from pathlib import Path
from typing import Any, cast

import chromadb

from docs_assistant.ingest import Section

COLLECTION = "sections"
FOLDER_FILE = "folder.txt"


class IndexBoundError(Exception):
    pass


class SectionStore:
    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._client = chromadb.PersistentClient(path=str(path))
        self._batch = self._client.get_max_batch_size()
        self._collection = self._client.get_or_create_collection(
            name=COLLECTION,
            metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def bind_folder(self, folder: str) -> None:
        marker = self._path / FOLDER_FILE
        if marker.exists():
            bound = marker.read_text(encoding="utf-8").strip()
            if bound != folder:
                raise IndexBoundError(
                    f"this index was built from {bound}. Use a different DOCS_ASSISTANT_INDEX for {folder}."
                )
            return
        marker.write_text(folder + "\n", encoding="utf-8")

    def space(self) -> str | None:
        return (self._collection.metadata or {}).get("hnsw:space")

    def file_state(self, file: str) -> tuple[set[str], set[str]]:
        found = self._collection.get(where={"file": file}, include=["metadatas"])
        hashes = {str(meta["file_hash"]) for meta in found["metadatas"] or []}
        return hashes, set(found["ids"])

    def add_sections(self, file: str, file_hash: str, sections: list[Section], vectors: list[list[float]]) -> None:
        if not sections:
            return
        for start in range(0, len(sections), self._batch):
            chunk = slice(start, start + self._batch)
            self._collection.upsert(
                ids=[section.section_id for section in sections[chunk]],
                embeddings=cast(Any, vectors[chunk]),
                documents=[section.text for section in sections[chunk]],
                metadatas=[_metadata(file, file_hash, section) for section in sections[chunk]],
            )

    def delete_sections_except(self, file: str, keep_ids: set[str]) -> None:
        found = self._collection.get(where={"file": file}, include=[])
        stale = [section_id for section_id in found["ids"] if section_id not in keep_ids]
        if stale:
            self._collection.delete(ids=stale)

    def remove_file(self, file: str) -> None:
        found = self._collection.get(where={"file": file}, include=[])
        if found["ids"]:
            self._collection.delete(ids=found["ids"])

    def indexed_files(self) -> set[str]:
        found = self._collection.get(include=["metadatas"])
        return {str(meta["file"]) for meta in found["metadatas"] or []}

    def count(self) -> int:
        return self._collection.count()

    def query(self, vector: list[float], top_k: int) -> list[dict[str, Any]]:
        if self._collection.count() == 0:
            return []
        result: Any = self._collection.query(
            query_embeddings=cast(Any, [vector]),
            n_results=min(top_k, self._collection.count()),
            include=["documents", "metadatas", "distances"],
        )
        hits = []
        for section_id, document, meta, distance in zip(
            result["ids"][0],
            result["documents"][0],
            result["metadatas"][0],
            result["distances"][0],
        ):
            hits.append(
                {
                    "section_id": section_id,
                    "text": document,
                    "file": meta["file"],
                    "heading_path": meta["heading_path"],
                    "page": meta["page"] if meta["page"] >= 0 else None,
                    "similarity": 1.0 - float(distance),
                }
            )
        return hits


def _metadata(file: str, file_hash: str, section: Section) -> dict[str, Any]:
    return {
        "file": file,
        "file_hash": file_hash,
        "heading_path": section.heading_path,
        "occurrence": section.occurrence,
        "page": section.page if section.page is not None else -1,
    }
