import tempfile
from pathlib import Path

from docs_assistant.answer import Answered, Refused, answer_question
from docs_assistant.config import DEFAULT_THRESHOLD
from docs_assistant.embedder import LocalEmbedder
from docs_assistant.ingest import ingest_folder
from docs_assistant.store import SectionStore

DOCUMENTS = {
    "returns.md": "# Returns\n\nItems can be returned within 30 days of delivery.",
    "shipping.md": "# Shipping\n\nStandard shipping takes three to five working days.",
}


class CitingModel:
    def answer(self, question, labelled_sections):
        return "Items can be returned within 30 days of delivery [1]."


def main():
    embedder = LocalEmbedder()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "docs"
        folder.mkdir()
        for name, text in DOCUMENTS.items():
            (folder / name).write_text(text, encoding="utf-8")
        store = SectionStore(Path(tmp) / "index")
        ingest_folder(folder, store, embedder)

        for question in ["How long do I have to return an item?", "Who won the last world cup?"]:
            print(f"Q: {question}")
            result = answer_question(store, embedder, CitingModel(), question, DEFAULT_THRESHOLD)
            if isinstance(result, Answered):
                print(f"A: {result.text}")
                print("   sources: " + ", ".join(hit.citation for hit in result.citations))
            else:
                assert isinstance(result, Refused)
                print("A: The documents do not cover this question.")
            print()


if __name__ == "__main__":
    main()
