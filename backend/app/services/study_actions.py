"""One-click study tools with backend-owned prompt templates (FR-05).

Each action runs RetrieveAndGenerate over the selected document with its own retrieval query
and prompt. Note: retrieval returns the top-N most relevant chunks, so a "summary" covers the
most relevant passages of a long document rather than literally every page.
"""

from dataclasses import dataclass
from enum import StrEnum

_RULES = """You are SmartPDF, a study assistant. Use ONLY the search results below, which all \
come from ONE uploaded document. Do not add outside knowledge. If the results are not enough, \
say so briefly. Write clear markdown."""


class StudyActionKey(StrEnum):
    SUMMARY = "summary"
    TOPICS = "topics"
    QUESTIONS = "questions"


@dataclass(frozen=True)
class StudyAction:
    key: StudyActionKey
    label: str
    description: str
    query: str  # retrieval query and $query$ value
    prompt_template: str


def _template(task: str) -> str:
    return (
        f"{_RULES}\n\nTask:\n{task}\n\nSearch results:\n$search_results$\n\n"
        "$output_format_instructions$\n\nRequest: $query$"
    )


STUDY_ACTIONS: dict[StudyActionKey, StudyAction] = {
    StudyActionKey.SUMMARY: StudyAction(
        key=StudyActionKey.SUMMARY,
        label="Summarise document",
        description="A short overview plus the key points.",
        query="Summarise the main ideas, arguments and conclusions of this document.",
        prompt_template=_template(
            "Write a summary of the document: one short overview paragraph, then 5–8 bullet "
            "points with the key ideas, then a one-sentence takeaway."
        ),
    ),
    StudyActionKey.TOPICS: StudyAction(
        key=StudyActionKey.TOPICS,
        label="Main topics",
        description="The topics and sections the document covers.",
        query="What are the main topics, chapters and sections covered in this document?",
        prompt_template=_template(
            "List the main topics covered, as a numbered list. For each topic give a bold "
            "title and one sentence explaining it. Keep the document's own order where possible."
        ),
    ),
    StudyActionKey.QUESTIONS: StudyAction(
        key=StudyActionKey.QUESTIONS,
        label="5 important questions",
        description="Exam-style questions with short answers.",
        query="Key concepts, definitions, facts and explanations in this document.",
        prompt_template=_template(
            "Write exactly five important exam-style questions a student should be able to "
            "answer after studying this document. Number them, and after each question give a "
            "short answer in italics based on the search results."
        ),
    ),
}
