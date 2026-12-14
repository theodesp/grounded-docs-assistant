# Spec Delta

## Purpose

Answers a question from the user's indexed documents, cites every source it uses, and refuses to guess when the documents do not cover the question.

## ADDED Requirements

### Requirement: Answers cite their sources
The system SHALL answer a question only from sections it retrieved, and SHALL list each section it used with its file name and heading path.

#### Scenario: Answer with citations
- **GIVEN** an indexed document that states the refund period
- **WHEN** a person asks about the refund period
- **THEN** the answer states it and cites the file name and heading path of that section

#### Scenario: Only retrieved sections are cited
- **WHEN** an answer is produced
- **THEN** every citation matches a section that was retrieved for that question

### Requirement: Citations come from the labels the model used
The system SHALL list as citations only the retrieved sections whose labels appear in the model's answer. A label that was not retrieved SHALL be marked as an unknown source and SHALL NOT be cited. If the answer uses no retrieved label, the system SHALL return a refusal that keeps the model's reply and lists the closest matches, so the reply is not presented as a sourced answer.

#### Scenario: Model uses one of three sources
- **GIVEN** three retrieved sections labelled [1], [2] and [3]
- **WHEN** the answer uses only [2]
- **THEN** the citation list contains only section [2]

#### Scenario: Model uses an unknown label
- **WHEN** the answer contains a label that was not retrieved
- **THEN** the reply is marked as citing an unknown source and the citation list is unchanged

#### Scenario: Model uses no retrieved label
- **WHEN** the answer contains no retrieved label
- **THEN** the system returns a refusal that shows the model's reply and the closest matches, and lists no citations

### Requirement: Refuse when the documents do not cover the question
The system SHALL refuse to answer, without calling the model, when the best match is below the refusal threshold. The refusal SHALL say the documents do not cover the question and SHALL list the closest matching sections.

#### Scenario: Question outside the documents
- **GIVEN** a question whose best match is below the threshold
- **WHEN** the question is asked
- **THEN** the system says the documents do not cover it, lists the closest matches, and does not call the model

#### Scenario: Question just above the threshold
- **GIVEN** a question whose best match is just above the threshold
- **WHEN** the question is asked
- **THEN** the system answers and calls the model

#### Scenario: Threshold applies to similarity, not distance
- **GIVEN** a best match whose cosine distance is 0.7, so its similarity is 0.3
- **WHEN** the threshold is 0.35
- **THEN** the system refuses and does not call the model

#### Scenario: Empty index
- **GIVEN** an index with no documents
- **WHEN** a question is asked
- **THEN** the system says no documents are indexed and does not call the model

### Requirement: The model sees only retrieved text
The system SHALL send the model only the retrieved sections and the question, and SHALL NOT send whole documents.

#### Scenario: Context is limited to retrieved sections
- **WHEN** the model is called
- **THEN** the prompt contains only the retrieved sections, each with its citation label

### Requirement: Grounding is a prompt goal that is measured, not a guarantee
The system SHALL instruct the model to answer only from the retrieved sections. Code enforces the refusal threshold and the citation rules. Whether the model stays inside the documents is checked by an evaluation with the real model, not by the tests.

#### Scenario: Evaluation covers unanswered questions
- **GIVEN** a fixed set of questions, some the documents do not cover
- **WHEN** the evaluation runs with the real model
- **THEN** the covered questions are answered with the expected citations, and the uncovered ones are refused or say the documents do not cover them, with no outside facts stated

### Requirement: Model failures give no answer
The system SHALL return an error and no answer when the model call fails or returns an empty reply.

#### Scenario: Model fails
- **GIVEN** a model that raises an error
- **WHEN** a question is asked
- **THEN** the system returns an error and no answer

#### Scenario: Model returns nothing
- **GIVEN** a model that returns an empty reply
- **WHEN** a question is asked
- **THEN** the system returns an error and no answer

### Requirement: Threshold is a setting with a safe default
The system SHALL read the refusal threshold from configuration, use a stated default when none is set, and reject a value outside its valid range with a clear error.

#### Scenario: Default threshold
- **WHEN** no threshold is configured
- **THEN** the default is used and the output shows it

#### Scenario: Out-of-range threshold
- **WHEN** the configured threshold is not between 0 and 1
- **THEN** the system stops with an error that names the setting
