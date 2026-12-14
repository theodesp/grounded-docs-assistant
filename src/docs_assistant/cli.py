import argparse
import os
import sys
from pathlib import Path
from typing import Any

from docs_assistant.answer import Answered, AnswerError, Refused, answer_question
from docs_assistant.config import ConfigError, load_config
from docs_assistant.embedder import LocalEmbedder
from docs_assistant.ingest import ingest_folder
from docs_assistant.model import AnswerModelError, ClaudeAnswerModel
from docs_assistant.store import IndexBoundError, SectionStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="docs_assistant", description="Answers from your own documents, with citations.")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser("ingest", help="Index a folder of .txt, .md and .pdf files")
    ingest.add_argument("folder")
    ask = commands.add_parser("ask", help="Ask a question about the indexed documents")
    ask.add_argument("question")
    return parser


def _run_ingest(folder: str, store: SectionStore, embedder: Any) -> int:
    root = Path(folder)
    if not root.is_dir():
        print(f"error: not a folder: {folder}", file=sys.stderr)
        return 1
    report = ingest_folder(root, store, embedder)
    for name in report.indexed:
        print(f"indexed: {name}")
    for name in report.unchanged:
        print(f"unchanged: {name}")
    for name, reason in report.skipped:
        print(f"skipped: {name} ({reason})")
    for name, reason in report.failed:
        print(f"failed: {name} ({reason})")
    for name in report.removed:
        print(f"removed: {name}")
    return 0


def _run_ask(question: str, config: Any, store: SectionStore, embedder: Any) -> int:
    if not config.api_key:
        print("error: missing environment variable: ANTHROPIC_API_KEY", file=sys.stderr)
        return 1
    from anthropic import Anthropic

    model = ClaudeAnswerModel(Anthropic(api_key=config.api_key), config.model_name)
    result = answer_question(store, embedder, model, question, config.threshold)
    if isinstance(result, Refused):
        if result.reason == "empty_index":
            print("No documents are indexed yet. Run the ingest command first.")
            return 0
        if result.reason == "no_source":
            print("The model replied, but did not cite any retrieved section, so it is not shown as an answer.")
            print(f"Its reply was: {result.reply}")
            print(f"(threshold {result.threshold:.2f})")
            print("Closest matches:")
            for hit in result.closest:
                print(f"  - {hit.citation} (similarity {hit.similarity:.2f})")
            return 0
        print(f"The documents do not cover this question. (threshold {result.threshold:.2f})")
        print("Closest matches:")
        for hit in result.closest:
            print(f"  - {hit.citation} (similarity {hit.similarity:.2f})")
        return 0
    assert isinstance(result, Answered)
    print(result.text)
    print()
    print("Sources:")
    for hit in result.citations:
        print(f"  - {hit.citation}")
    if result.unknown_sources:
        print(f"Note: the answer cites unknown sources: {', '.join(result.unknown_sources)}")
    print(f"(threshold {result.threshold:.2f})")
    return 0


def main(argv: list[str] | None = None, embedder: Any = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        config = load_config(os.environ)
        store = SectionStore(config.index_path)
        active_embedder = embedder if embedder is not None else LocalEmbedder()
        if args.command == "ingest":
            return _run_ingest(args.folder, store, active_embedder)
        return _run_ask(args.question, config, store, active_embedder)
    except (ConfigError, AnswerError, AnswerModelError, IndexBoundError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
