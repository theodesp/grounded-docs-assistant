# Proposal

## Why

People want answers from their own documents without reading them all. A plain chatbot invents answers when the documents are silent, and nobody can check where an answer came from. We want an assistant that answers only from the documents, cites each source, and says "I don't know" when the documents don't cover the question.

## What Changes

- Add a command that ingests a folder of text, Markdown and PDF files into a local index.
- Add a command that takes a question, searches the index, and returns an answer with citations (file name and section) or a clear "not covered" response with the closest matching documents.
- Add a refusal threshold. When the best match scores below it, the assistant does not call the model and says the documents don't cover the question.
- Write the answer with a model behind a small interface, so the provider can change.
- Treat document text as untrusted, so instructions inside a document cannot change the rules or the citations.
- Ship tests that use fake documents and a fake model only.

Out of scope for this change:

- A web interface.
- Watching a folder for changes. Re-ingesting is a manual command.
- Images and scanned PDFs without text.
- Answers that combine documents with outside knowledge.
- Multiple users or access control.

## Capabilities

### New Capabilities
- `document-ingestion`: reading text, Markdown and PDF files from a folder, splitting them into sections, and storing them in a local index.
- `grounded-answers`: answering a question from the index with citations, and refusing with the closest matches when the documents don't cover it.
- `untrusted-document-text`: keeping instructions found inside documents from changing the assistant's rules, citations, or refusal behavior.

### Modified Capabilities

None. This is a new project and has no existing specs.

## Impact

- New Python package. Local vector store (ChromaDB) for the index, with the fact that it runs on the user's machine.
- PDF text extraction with a Python library, and no network call for it.
- A model provider key, supplied through an environment variable.
- Documents stay on the user's machine, except the text sent to the model for each question.
