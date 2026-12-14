from chromadb.utils.embedding_functions import DefaultEmbeddingFunction


class LocalEmbedder:
    def __init__(self) -> None:
        self._function = DefaultEmbeddingFunction()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[float(value) for value in vector] for vector in self._function(texts)]
