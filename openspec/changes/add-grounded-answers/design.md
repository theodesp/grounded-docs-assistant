# Design

## Context

New project with no code. See proposal.md for the motivation. The assistant has two steps that can fail in different ways: finding the right sections, and writing an answer from them. The safety rules depend on keeping those steps separate: the refusal check runs on retrieval scores before any model call, and citations come from retrieval, not from the model.

Decisions made when this change was proposed. Change them here if they are wrong:
- The user runs a command-line tool. There is no web interface.
- The question and answer are in English. Documents may be in any language the model handles.
- ChromaDB is the first vector store, and it runs embedded on the user's machine with a local folder for storage.

## Goals / Non-Goals

**Goals:**
- Every citation traces to a retrieved section, by construction.
- A refusal happens before any model call, and it is covered by tests on both sides of the threshold.
- Re-ingesting is safe: unchanged files do nothing, edited files replace their sections, deleted files are removed.
- Everything runs and is tested with fake documents, a fake embedder, and a fake model.

**Non-Goals:**
- Reranking, hybrid search, or query rewriting in this version.
- Answering from outside knowledge.
- Watching folders or running in the background.

## Decisions

**1. Two steps with a seam between them.**
`retrieve(question) -> list[Hit]` returns scored sections. `answer(question) -> Result` calls retrieval, applies the threshold, and only then calls the model. The model step receives the hits and nothing else. Tests can call retrieval alone to check the threshold.

**2. Citation labels are assigned by code, and only used labels are cited.**
Each retrieved section gets a label like `[1]`, `[2]`, chosen by the code, and the prompt shows the label next to the section. After the model replies, the citation list is the retrieved sections whose labels appear in the answer. A label that was not retrieved is marked as an unknown source and is not cited. If no retrieved label appears, the system returns a refusal that keeps the reply and shows the closest matches, and it is not presented as a sourced answer.

**3. Stable section identifiers.**
An identifier is the file path (relative to the folder), the heading path, and the section's position among sections with the same heading path, hashed with SHA-256. The same content in the same place always gets the same identifier, so re-ingesting an unchanged file is a no-op, and two identical headings in one file keep separate sections. Each file also stores a content hash, so an edited file is detected even when headings stay the same.

**4. Refusal threshold on similarity, default 0.35.**
The ChromaDB collection is created with cosine space. Chroma returns cosine distance, and the code converts it to similarity with `similarity = 1 - distance`. The code refuses when the best similarity is below the threshold, and answers when it is at or above it. The threshold is a setting, must be between 0 and 1, and the output shows it on every refusal and answer.
The default is a starting point, not a measured value. Task 4.2 records scores with the real embedder on a fixed fixture, and the README tells users to tune it on their own documents.

**5. The embedder and the model are separate interfaces.**
`Embedder.embed(texts) -> list[list[float]]` and `DraftModel`-style `AnswerModel.answer(question, labelled_sections) -> str`. Fakes for both are in the tests. The ChromaDB store uses the embedder for its vectors. A default local embedding model is chosen at implementation time and recorded in the design when it is picked.

**6. Untrusted document text is quoted with a random boundary.**
The same pattern as the email drafter: a random token per call, checked against the document text, placed around the retrieved sections. The system message says that text between the boundaries is data.

**7. PDF text extraction is local, one section per page.**
A Python PDF library reads the text page by page. Each page is a section, and its citation shows the file name and page number. Scanned PDFs with no text layer are skipped and reported, because OCR is out of scope.

**8. Ingestion is idempotent and per file, and never half-updated.**
For each file, ingestion compares its content hash with the stored one. Changed files are updated in this order: add the new sections, delete the old section identifiers, then write the new content hash. A stop at any point leaves the file with its old sections, its new ones, or both, and the next run finishes the job because the hash was not yet written. Files that fail to read have their sections removed and are reported. Other files continue.

**9. Layout.**
`src/docs_assistant/` with modules: `ingest.py` (reading, splitting, hashing), `store.py` (ChromaDB wrapper), `retrieve.py` (scoring and threshold), `answer.py` (prompt, model call, citations), `model.py` (interface and Claude implementation), `config.py`, `cli.py`. Tests in `tests/` with fake documents, a fake embedder and a fake model.

**10. Sections are at most 4000 characters.**
Long sections, including long text with no headings, are split at paragraph breaks, and each part is named with its part number. This keeps retrieved context small and limits what one citation can contain.

**12. One index belongs to one folder.**
The index records the folder it was built from, in a small file inside the index folder. The file is used rather than the collection metadata, because changing collection metadata in ChromaDB can silently drop the cosine setting. Ingesting another folder into the same index is refused. Two folders each need their own index, set with `DOCS_ASSISTANT_INDEX`. Within one folder, relative file names are unique, so there are no collisions.

**13. Writes are batched.**
ChromaDB rejects writes above its batch limit, so sections are written in batches of the client's maximum size.

**11. Real-model and real-embedder checks run outside CI.**
The threshold check (task 4.2) and the grounding evaluation (task 4.8) need a local embedding model or a model key. They run by hand, and the results are recorded in the README. CI runs only the fake-based tests.

## Risks / Trade-offs

- [The threshold is wrong for the user's documents] → It is a setting, the output shows the score of every refusal, and the README explains how to tune it.
- [The model answers from its own knowledge] → It is told not to, and the evaluation in task 4.8 measures it with the real model. Code cannot stop it, so the README says so.
- [A close but wrong section gets cited] → The citation shows the section, so the user can check it. The model is told to answer only from the sections.
- [The embedding model is slow or large on a laptop] → The embedder is behind an interface, so a lighter one can be used. Ingestion is a one-time cost per document.
- [PDF text extraction garbles tables and columns] → Documented as a limit. The user sees the section text in the citation.
- [The vector store keeps stale sections after a bug] → Re-ingesting a changed file replaces its sections, and a test covers that path.
