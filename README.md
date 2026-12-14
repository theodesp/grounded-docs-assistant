# Docs Assistant

Answers questions from your own documents, and cites each source. When the documents don't cover a question, it says so and shows the closest matches. It never guesses.

## Status

Ingestion, retrieval, refusal, citations, and the command line are tested with fake documents and a fake model. The real embedder was checked on a small set of questions (see below). The grounding check with the real answer model has been written but not yet run on your documents. Read a few answers against their sources before you rely on it.

## Try it with no keys

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
python examples/demo.py
pytest
ruff check .
mypy
```

The first run downloads a small local embedding model (about 80 MB) once. After that, nothing leaves your machine except the text of the question and the retrieved sections sent to the answer model.

## Use it on your documents

```bash
export ANTHROPIC_API_KEY=...            # your key, never committed
python -m docs_assistant ingest ./my-docs
python -m docs_assistant ask "How long do refunds take?"
```

Ingestion reads `.txt`, `.md` and `.pdf` files in the folder and its subfolders. Other files are listed as skipped. Run `ingest` again after you change documents: only changed files are updated, and deleted files are removed from the index.

## One index per folder

An index belongs to one folder. If you ingest a different folder into it, the command stops and names the folder the index was built from. To keep two folders, give each its own index:

```bash
DOCS_ASSISTANT_INDEX=./index-policies python -m docs_assistant ingest ./policies
DOCS_ASSISTANT_INDEX=./index-manuals python -m docs_assistant ingest ./manuals
```

## Settings

| Variable | Default | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Needed for `ask` only |
| `DOCS_ASSISTANT_MODEL` | `claude-sonnet-5-5` | Answer model name |
| `DOCS_ASSISTANT_INDEX` | `./index` | Where the index is stored |
| `DOCS_ASSISTANT_THRESHOLD` | `0.35` | Refusal threshold, between 0 and 1 |

## Tuning the threshold

The threshold decides when the assistant refuses. A question whose best match scores below it is refused without calling the model. Every answer and refusal prints the threshold it used.

On a small test set of three documents, relevant questions scored between about 0.5 and 0.7, and unrelated questions scored near 0 or below. The default of 0.35 sits in the gap. Your documents may score differently. If you see answers to questions your documents don't cover, raise the threshold. If you see refusals for questions they do cover, lower it. Check a few of each before you change it.

To run the threshold check yourself, run `DOCS_ASSISTANT_REAL_EMBEDDER=1 pytest tests/test_real_checks.py`. To run the grounding check with the real answer model, set `DOCS_ASSISTANT_REAL_MODEL=1` and `ANTHROPIC_API_KEY`.

## Limits

- **Empty files are skipped.** A file with no text is listed as skipped, not indexed.
- **Scanned PDFs are skipped.** Only PDFs with a text layer are read. OCR is not included. Tables and multi-column layouts may come out in the wrong order.
- **Outside knowledge is a prompt goal, not a guarantee.** The code refuses below the threshold and only cites retrieved sections. Whether the model stays inside the documents when it does answer is checked by the grounding evaluation, not by the code.
- **One user, one folder.** There is no access control. Anyone who can run the command can read the index.
- **Long sections are split.** Sections are capped at 4000 characters, so a citation covers part of a long section.
- **Citations show the file and heading, or the page for PDFs.** Check the source before you act on an answer.
- **A reply without a source is shown as a refusal.** If the model answers without citing a section, the command shows its reply under "did not cite any retrieved section" and lists the closest matches.
