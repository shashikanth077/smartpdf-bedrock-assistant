"""Contract tests for RetrieveAndGenerate using botocore's Stubber (no AWS calls)."""

import boto3
import pytest
from botocore.stub import ANY, Stubber

from app.clients.bedrock_rag_client import (
    PAGE_KEY,
    PROMPT_TEMPLATE,
    SOURCE_URI_KEY,
    BedrockRagClient,
    parse_citations,
)
from app.core.errors import BedrockError

KB = "KB12345678"
MODEL = "arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-lite-v1:0"
URI = "s3://bucket/documents/doc-1/ml.pdf"


def _expected(session_id=None):
    params = {
        "input": {"text": "What is ML?"},
        "retrieveAndGenerateConfiguration": {
            "type": "KNOWLEDGE_BASE",
            "knowledgeBaseConfiguration": {
                "knowledgeBaseId": KB,
                "modelArn": MODEL,
                "retrievalConfiguration": {
                    "vectorSearchConfiguration": {
                        "numberOfResults": 6,
                        "filter": {"equals": {"key": SOURCE_URI_KEY, "value": URI}},
                    }
                },
                "generationConfiguration": {
                    "promptTemplate": {"textPromptTemplate": ANY},
                    "inferenceConfig": {
                        "textInferenceConfig": {"maxTokens": 700, "temperature": 0.2}
                    },
                },
            },
        },
    }
    if session_id:
        params["sessionId"] = session_id
    return params


def _ref(text, page, uri=URI):
    return {
        "content": {"text": text},
        "location": {"type": "S3", "s3Location": {"uri": uri}},
        "metadata": {PAGE_KEY: page, SOURCE_URI_KEY: uri},
    }


def _response(session="sess-9"):
    return {
        "sessionId": session,
        "output": {"text": " ML is learning from data. "},
        "citations": [
            {"generatedResponsePart": {"textResponsePart": {"text": "ML is…"}},
             "retrievedReferences": [_ref("Machine   learning is\nlearning from data.", 4.0)]},
            {"generatedResponsePart": {"textResponsePart": {"text": "…"}},
             "retrievedReferences": [_ref("Intro text", 1.0),
                                     _ref("Machine learning is learning from data.", 4.0)]},
        ],
    }


@pytest.fixture
def stubbed():
    boto = boto3.client("bedrock-agent-runtime", region_name="us-east-1")
    with Stubber(boto) as stub:
        yield BedrockRagClient(boto, KB, MODEL), stub
        stub.assert_no_pending_responses()


def test_prompt_template_has_required_placeholders():
    for placeholder in ("$search_results$", "$output_format_instructions$", "$query$"):
        assert placeholder in PROMPT_TEMPLATE


def test_ask_filters_by_document_and_parses(stubbed):
    """FR-03.2: retrieval is scoped to the document's source URI."""
    client, stub = stubbed
    stub.add_response("retrieve_and_generate", _response(), _expected())
    out = client.ask("What is ML?", URI)
    assert out.answer == "ML is learning from data."
    assert out.session_id == "sess-9"
    assert [c.page for c in out.citations] == [1, 4]  # deduped, sorted by page
    assert out.citations[1].excerpt == "Machine learning is learning from data."


def test_ask_passes_session_for_follow_up(stubbed):
    client, stub = stubbed
    stub.add_response("retrieve_and_generate", _response("sess-1"), _expected("sess-1"))
    assert client.ask("What is ML?", URI, "sess-1").session_id == "sess-1"


def test_expired_session_retries_without_session(stubbed):
    client, stub = stubbed
    stub.add_client_error("retrieve_and_generate", "ValidationException", http_status_code=400)
    stub.add_response("retrieve_and_generate", _response("new"), _expected())
    assert client.ask("What is ML?", URI, "old").session_id == "new"


def test_errors_map_to_bedrock_error(stubbed):
    client, stub = stubbed
    stub.add_client_error("retrieve_and_generate", "ThrottlingException", http_status_code=429)
    with pytest.raises(BedrockError):
        client.ask("What is ML?", URI)


def test_parse_citations_truncates_and_handles_missing_page():
    long_text = "word " * 200
    resp = {"citations": [{"retrievedReferences": [
        {"content": {"text": long_text}, "metadata": {}},
        {"content": {"text": ""}},
        {"content": {"text": "p"}, "metadata": {PAGE_KEY: "not-a-number"}},
    ]}]}
    cits = parse_citations(resp)
    assert len(cits) == 2
    assert all(c.page is None for c in cits)
    assert len(cits[0].excerpt) <= 300 and cits[0].excerpt.endswith("…")


def test_parse_citations_empty():
    assert parse_citations({}) == []


def test_ask_applies_study_tool_overrides(stubbed):
    client, stub = stubbed
    expected = _expected()
    kb_conf = expected["retrieveAndGenerateConfiguration"]["knowledgeBaseConfiguration"]
    kb_conf["retrievalConfiguration"]["vectorSearchConfiguration"]["numberOfResults"] = 12
    kb_conf["generationConfiguration"]["promptTemplate"]["textPromptTemplate"] = "T $query$"
    kb_conf["generationConfiguration"]["inferenceConfig"]["textInferenceConfig"]["maxTokens"] = 1000
    stub.add_response("retrieve_and_generate", _response(), expected)
    out = client.ask(
        "What is ML?", URI, prompt_template="T $query$", number_of_results=12, max_tokens=1000
    )
    assert out.session_id == "sess-9"
