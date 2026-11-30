"""Bedrock RetrieveAndGenerate client (bedrock-agent-runtime) – FR-03, FR-04.

Retrieval is ALWAYS filtered to one document's S3 URI so answers never mix PDFs.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from botocore.exceptions import BotoCoreError, ClientError

from app.core.errors import BedrockError
from app.schemas.chat import Citation

logger = logging.getLogger(__name__)

SOURCE_URI_KEY = "x-amz-bedrock-kb-source-uri"
PAGE_KEY = "x-amz-bedrock-kb-document-page-number"
EXCERPT_CHARS = 300

PROMPT_TEMPLATE = """You are SmartPDF, a study assistant that answers questions about ONE uploaded \
document. Use ONLY the search results below, which come from that document.

Rules:
- If the search results do not contain the answer, say: "I couldn't find that in this \
document." Do not use outside knowledge.
- Be clear and concise. Use simple language when asked to explain or simplify.
- Use short paragraphs or bullet lists; markdown is allowed.

Search results:
$search_results$

$output_format_instructions$

Question: $query$"""


@dataclass(frozen=True)
class RagAnswer:
    answer: str
    session_id: str | None
    citations: list[Citation] = field(default_factory=list)


def _page(metadata: dict[str, Any]) -> int | None:
    value = metadata.get(PAGE_KEY)
    try:
        return int(float(value)) if value is not None else None
    except (TypeError, ValueError):
        return None


def parse_citations(response: dict[str, Any]) -> list[Citation]:
    """Flatten retrievedReferences into unique citations ordered by page (FR-04.2)."""
    seen: set[tuple[int | None, str]] = set()
    out: list[Citation] = []
    for citation in response.get("citations") or []:
        for ref in citation.get("retrievedReferences") or []:
            text = " ".join(((ref.get("content") or {}).get("text") or "").split())
            if not text:
                continue
            excerpt = text if len(text) <= EXCERPT_CHARS else text[: EXCERPT_CHARS - 1] + "…"
            page = _page(ref.get("metadata") or {})
            if (page, excerpt) in seen:
                continue
            seen.add((page, excerpt))
            uri = ((ref.get("location") or {}).get("s3Location") or {}).get("uri")
            out.append(Citation(page=page, excerpt=excerpt, source_uri=uri))
    out.sort(key=lambda c: (c.page is None, c.page or 0))
    return out


class BedrockRagClient:
    def __init__(
        self,
        client: Any,
        knowledge_base_id: str,
        model_arn: str,
        *,
        number_of_results: int = 6,
        max_tokens: int = 700,
        temperature: float = 0.2,
    ) -> None:
        self._client = client
        self._kb_id = knowledge_base_id
        self._model_arn = model_arn
        self._n = number_of_results
        self._max_tokens = max_tokens
        self._temperature = temperature

    def _config(
        self,
        source_uri: str,
        *,
        prompt_template: str | None = None,
        number_of_results: int | None = None,
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        return {
            "type": "KNOWLEDGE_BASE",
            "knowledgeBaseConfiguration": {
                "knowledgeBaseId": self._kb_id,
                "modelArn": self._model_arn,
                "retrievalConfiguration": {
                    "vectorSearchConfiguration": {
                        "numberOfResults": number_of_results or self._n,
                        "filter": {"equals": {"key": SOURCE_URI_KEY, "value": source_uri}},
                    }
                },
                "generationConfiguration": {
                    "promptTemplate": {"textPromptTemplate": prompt_template or PROMPT_TEMPLATE},
                    "inferenceConfig": {
                        "textInferenceConfig": {
                            "maxTokens": max_tokens or self._max_tokens,
                            "temperature": self._temperature,
                        }
                    },
                },
            },
        }

    def _call(
        self, question: str, source_uri: str, session_id: str | None, overrides: dict[str, Any]
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "input": {"text": question},
            "retrieveAndGenerateConfiguration": self._config(source_uri, **overrides),
        }
        if session_id:
            kwargs["sessionId"] = session_id
        return self._client.retrieve_and_generate(**kwargs)

    def ask(
        self,
        question: str,
        source_uri: str,
        session_id: str | None = None,
        *,
        prompt_template: str | None = None,
        number_of_results: int | None = None,
        max_tokens: int | None = None,
    ) -> RagAnswer:
        """Answer from one document. Optional overrides are used by the study tools (FR-05)."""
        overrides = {
            "prompt_template": prompt_template,
            "number_of_results": number_of_results,
            "max_tokens": max_tokens,
        }
        try:
            try:
                resp = self._call(question, source_uri, session_id, overrides)
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code")
                # Expired/unknown session: start a fresh conversation instead of failing.
                if session_id and code in ("ValidationException", "ResourceNotFoundException"):
                    logger.info("Session rejected (%s); starting a new one", code)
                    resp = self._call(question, source_uri, None, overrides)
                else:
                    raise
        except (ClientError, BotoCoreError) as exc:
            logger.error("retrieve_and_generate failed: %s", exc)
            raise BedrockError() from exc
        return RagAnswer(
            answer=((resp.get("output") or {}).get("text") or "").strip(),
            session_id=resp.get("sessionId"),
            citations=parse_citations(resp),
        )
