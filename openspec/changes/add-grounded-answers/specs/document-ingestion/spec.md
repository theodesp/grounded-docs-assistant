# Spec Delta

## Purpose

Reads the user's documents from a folder, splits them into sections with a stable identity, and stores them in a local index that the answer step can search.

## ADDED Requirements

### Requirement: Read text, Markdown and PDF files
The system SHALL read every `.txt`, `.md` and `.pdf` file in a given folder and its subfolders, and SHALL skip every other file type with a note in the output.

#### Scenario: Supported files are indexed
- **GIVEN** a folder with a text file, a Markdown file and a PDF with text
- **WHEN** ingestion runs
- **THEN** all three files are stored in the index

#### Scenario: Unsupported files are skipped
- **GIVEN** a folder with a `.docx` file
- **WHEN** ingestion runs
- **THEN** the file is not indexed and the output names it as skipped

#### Scenario: PDF is split by page
- **GIVEN** a PDF with three pages of text
- **WHEN** it is ingested
- **THEN** each page is a section named by the file path and page number

#### Scenario: Empty text file
- **GIVEN** a text file that contains only whitespace
- **WHEN** ingestion runs
- **THEN** the file is skipped with the reason "no text" and is not marked as indexed

#### Scenario: PDF without text
- **GIVEN** a PDF that has no extractable text
- **WHEN** ingestion runs
- **THEN** the file is skipped and the output says it has no text

### Requirement: Sections carry a stable identity
The system SHALL split each document into sections at its headings, and SHALL give each section an identifier made from the file path, the heading path and the section's position among sections with the same heading path, so that the same content gives the same identifier on every run. No section SHALL be longer than 4000 characters.

#### Scenario: Markdown headings define sections
- **GIVEN** a Markdown file with headings "Refunds" and "Refunds > Exceptions"
- **WHEN** it is ingested
- **THEN** each heading starts its own section, and the section keeps its heading path

#### Scenario: Plain text without headings
- **GIVEN** a text file with no headings and fewer characters than the section limit
- **WHEN** it is ingested
- **THEN** the file is one section, named by its file path

#### Scenario: Long text without headings
- **GIVEN** a text file with no headings and more characters than the section limit
- **WHEN** it is ingested
- **THEN** it is split at paragraph breaks into sections within the limit, each named by its file path and part number

#### Scenario: Text before the first heading
- **GIVEN** a Markdown file with text before its first heading
- **WHEN** it is ingested
- **THEN** that text is its own section with an empty heading path

#### Scenario: Heading-like line inside a code block
- **GIVEN** a Markdown file with a code block that contains a line starting with `#`
- **WHEN** it is ingested
- **THEN** that line is part of the section text and does not start a new section

#### Scenario: Byte order mark at the start of a file
- **GIVEN** a Markdown file that starts with a byte order mark and then a heading
- **WHEN** it is ingested
- **THEN** the first heading is recognised and its path is kept

#### Scenario: Duplicate headings keep separate sections
- **GIVEN** a file with two "## Notes" sections under the same "# Refunds" heading
- **WHEN** it is ingested
- **THEN** each has its own identifier and both are searchable

#### Scenario: Re-running gives the same identifiers
- **GIVEN** a folder that was already ingested and has not changed
- **WHEN** ingestion runs again
- **THEN** the identifiers are the same and no section is duplicated

### Requirement: Changed and unreadable documents replace or drop their old sections
The system SHALL replace the sections of a file when that file changes, SHALL remove the sections of a file that was deleted, and SHALL remove the sections of any indexed file that can no longer be read. Each file's sections SHALL be replaced in an order that leaves the file searchable or empty, never half-updated.

#### Scenario: Edited file
- **GIVEN** a file that was indexed and then edited
- **WHEN** ingestion runs
- **THEN** only the new sections of that file are in the index

#### Scenario: Previously indexed file now fails to read
- **GIVEN** a PDF that was indexed and is now corrupt
- **WHEN** ingestion runs
- **THEN** its old sections are removed and the output names the file and the reason

#### Scenario: Interrupted update
- **GIVEN** an update stopped after the new sections were added and before the old ones were removed
- **WHEN** ingestion runs again
- **THEN** the file ends with only its current sections

#### Scenario: Deleted file
- **GIVEN** a file that was indexed and then deleted
- **WHEN** ingestion runs
- **THEN** its sections are removed from the index

### Requirement: An index belongs to one folder
The system SHALL record the folder an index was built from. Ingesting a different folder into that index SHALL be refused with an error that names the folder the index was built from, and the index SHALL NOT change.

#### Scenario: Second folder is refused
- **GIVEN** an index built from folder A
- **WHEN** folder B is ingested into the same index
- **THEN** the system stops with an error that names folder A, and the index is unchanged

#### Scenario: Same file name in separate indexes
- **GIVEN** two folders that each contain a file named `notes.txt`, and one index for each folder
- **WHEN** both are ingested
- **THEN** each index holds only its own folder's text

### Requirement: Ingestion never sends document text
The system SHALL store and search documents locally, and SHALL NOT send document text to any network service during ingestion.

#### Scenario: No network during ingestion
- **WHEN** ingestion runs
- **THEN** no network request is made

### Requirement: Failures are reported per file
The system SHALL continue with the other files when one file cannot be read, and SHALL report the file name and the reason.

#### Scenario: Corrupt PDF
- **GIVEN** a folder with a corrupt PDF and a good text file
- **WHEN** ingestion runs
- **THEN** the good file is indexed, and the output names the corrupt file and the reason
