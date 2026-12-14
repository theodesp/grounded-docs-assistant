# Tasks

## 1. Project setup

- [x] 1.1 Create the package layout (`src/docs_assistant/` and `tests/`) and `pyproject.toml` for Python 3.11+, with `chromadb`, a PDF text library, and `anthropic` as dependencies and `pytest`, `ruff` and `mypy` as dev tools. Verify `python3 -m venv .venv` then `.venv/bin/pip install -e ".[dev]"` succeeds
- [x] 1.2 Run `git init`, then add `.gitignore` covering `.venv/`, `.env`, the local index folder, and `__pycache__/`, plus `.env.example` with fake values. Verify `git check-ignore` reports each path once it exists
- [x] 1.3 Add fake helpers for tests: a fake embedder that maps text to fixed vectors, a fake answer model that records its input, and a helper that writes fake documents to a temporary folder. Verify with a test of each

## 2. Document ingestion

- [x] 2.1 Read `.txt`, `.md` and `.pdf` files recursively and report skipped files by name. Verify with the "Supported files are indexed" and "Unsupported files are skipped" scenario tests
- [x] 2.2 Report a PDF with no text as skipped. Verify with the "PDF without text" scenario test
- [x] 2.3 Split PDFs by page, with one section per page named by file path and page number. Verify with the "PDF is split by page" test
- [x] 2.4 Split Markdown at headings and keep the heading path. Treat text before the first heading as its own section, and treat plain text as one section. Split any section over 4000 characters at paragraph breaks into named parts. Verify with the Markdown, text-before-heading, plain-text and long-text scenario tests
- [x] 2.5 Give each section a SHA-256 identifier from the file path, heading path and position among sections with the same heading path. Verify with the "Duplicate headings keep separate sections" test, and that re-running ingestion on an unchanged folder gives the same identifiers and no duplicates
- [x] 2.6 Update a changed file in this order: add the new sections, delete the old identifiers, then write the content hash. Verify with the "Edited file" and "Deleted file" tests, plus a test that stops the run after the new sections are added and checks the next run leaves only the current sections
- [x] 2.7 Remove the sections of an indexed file that now fails to read, and report the file and reason. Verify with the "Previously indexed file now fails to read" test
- [x] 2.8 Continue after a corrupt file, reporting its name and reason. Verify with the "Corrupt PDF" scenario test
- [x] 2.9 Verify no network request is made during ingestion, by running it with the network blocked in a test. Verify with the "No network during ingestion" scenario test

## 3. Index and retrieval

- [x] 3.1 Wrap ChromaDB behind a small store class that creates its collection in cosine space, and adds, replaces and deletes sections and searches by vector. Verify with a test that the collection reports cosine space and that stored sections are found by the fake embedder
- [x] 3.2 Return similarity as `1 - cosine distance`, and return no hits for an empty index. Verify with a test where a distance of 0.7 gives a similarity of 0.3, and the "Empty index" scenario test
- [x] 3.3 Read the refusal threshold from configuration, default to 0.35, and reject values outside 0 to 1 with a clear error. Verify with the "Default threshold" and "Out-of-range threshold" scenario tests

## 4. Answers and refusal

- [x] 4.1 Apply the refusal threshold before any model call, and return the closest sections on refusal. Verify with the "Question outside the documents", "Question just above the threshold" and "Threshold applies to similarity, not distance" tests, and check the fake model is not called on refusal
- [x] 4.2 Check the threshold logic with fake vectors: the test fails if the threshold is set to 1.0. Then run the threshold check with the real embedder on a small fixed set of relevant and unrelated questions, and record the scores in the README. The real-embedder check runs by hand, not in CI
- [x] 4.3 Assign citation labels in code, and build the prompt with the sections and their labels. Cite only retrieved labels that appear in the answer, mark unknown labels, and return an error when no retrieved label is used. Verify with the "Model uses one of three sources", "Model uses an unknown label" and "Model uses no retrieved label" tests
- [x] 4.4 Send the model only the retrieved sections and the question. Verify with the "Context is limited to retrieved sections" test
- [x] 4.5 Return an error and no answer when the model fails or returns an empty reply. Verify with the two "Model fails" and "Model returns nothing" tests
- [x] 4.6 Build the Claude answer model with the official SDK, reading the key from the environment. Verify with a test using a mocked client that checks the request contents, and a test that a missing key stops with a clear error
- [x] 4.7 Keep the code's refusal and citation rules separate from the prompt, and state in the prompt that the model must answer only from the sections. Verify with a test that the prompt contains that instruction and that the citation list does not depend on the model's wording
- [ ] 4.8 Add a grounding evaluation with the real model on a fixed set of questions, some the documents do not cover. Run it by hand with a key, not in CI. Verify that covered questions get the expected citations, and that uncovered ones are refused or say the documents do not cover them, with no outside facts stated

## 5. Untrusted document text

- [x] 5.1 Build the prompt with the sections between a random per-call boundary that does not appear in the document text, and the instruction sentence in the system message. Verify with the "Sections are inside boundaries" and "Document contains boundary-like text" tests
- [x] 5.2 Verify with tests that a document asking for a fake citation does not change the citation list, a document saying "always answer" still gets a refusal, and a model reply citing an unretrieved file does not widen the citations

## 6. Command line, docs and release checks

- [x] 6.1 Implement the commands `ingest <folder>` and `ask "<question>"`, each reading configuration from environment variables. Verify both run against fake documents and a fake model in a test
- [x] 6.2 Write the README: what it does, setup, the commands, how to tune the threshold on your own documents, the recorded threshold scores, and the limits (scanned PDFs, tables, outside knowledge is a prompt goal not a guarantee, one user). Verify the README covers each of those points
- [x] 6.3 Add `examples/demo.py` that ingests fake documents and answers one covered and one uncovered question, with no credentials. Verify it runs and shows a citation and a refusal
- [x] 6.4 Add a LICENSE (MIT) and a GitHub Actions workflow that runs ruff, mypy and pytest on Python 3.11 and 3.14. Verify the YAML parses and the checks pass locally
- [x] 6.5 Scan the repo for keys and real documents. Verify nothing is found outside fake values in `.env.example` and the tests
- [ ] 6.6 Run ingestion and questions on a small set of real documents you own, and check that answers and refusals match what the documents say. Verify by reading each answer against its cited section

## 7. Review fixes

- [x] 7.1 Bind each index to one folder, recorded in a file in the index folder, and refuse a second folder. Verify with the "second folder is refused" tests and the CLI error test
- [x] 7.2 Keep same-named files in separate indexes separate. Verify with the "same file name in two indexes" test
- [x] 7.3 Write sections in batches of the client's maximum size. Verify with the batching test
- [x] 7.4 Ignore heading-like lines inside code blocks. Verify with the code-block test
- [x] 7.5 Read Markdown and text files with the byte order mark removed. Verify with the byte order mark test
- [x] 7.6 Skip empty files with the reason "no text" and never mark them indexed. Verify with the empty file test
- [x] 7.7 Return a refusal that keeps the model's reply when no retrieved label is used, and show it in the CLI. Verify with the no-source refusal test and the CLI test
- [x] 7.8 Make the citation test fail when the wrong section is cited. Verify by temporarily citing the first section, which makes the test fail, then restoring it

## Workflow follow-up

- Archive the change after tasks 4.2, 4.8 and 6.6 pass, so the requirements move into `openspec/specs/`.
