from pathlib import Path


class FakeEmbedder:
    def __init__(self, vectors: dict[str, list[float]] | None = None, default: list[float] | None = None) -> None:
        self._vectors = vectors or {}
        self._default = default or [1.0, 0.0]
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [self._vectors.get(text, self._default) for text in texts]


class FakeAnswerModel:
    def __init__(self, reply: str = "Refunds are allowed within 30 days [1].", error: Exception | None = None) -> None:
        self.reply = reply
        self._error = error
        self.calls: list[tuple[str, list]] = []

    def answer(self, question: str, labelled_sections: list) -> str:
        self.calls.append((question, labelled_sections))
        if self._error is not None:
            raise self._error
        return self.reply


def write_docs(root: Path, files: dict[str, str]) -> Path:
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root
