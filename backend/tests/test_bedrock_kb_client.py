"""Contract tests for the real boto3 bedrock-agent client using botocore's Stubber."""

import boto3
import pytest
from botocore.stub import ANY, Stubber

from app.clients.bedrock_kb_client import BedrockKnowledgeBaseClient
from app.core.errors import BedrockError, IngestionInProgressError

KB, DS = "KB12345678", "DS12345678"


@pytest.fixture
def stubbed():
    boto = boto3.client("bedrock-agent", region_name="us-east-1")
    with Stubber(boto) as stub:
        yield BedrockKnowledgeBaseClient(boto, KB, DS), stub
        stub.assert_no_pending_responses()


def _job(status, **extra):
    return {
        "knowledgeBaseId": KB, "dataSourceId": DS, "ingestionJobId": "J1", "status": status,
        "startedAt": "2026-01-01T00:00:00Z", "updatedAt": "2026-01-01T00:00:00Z", **extra,
    }


def test_start_ingestion_job(stubbed):
    client, stub = stubbed
    stub.add_response(
        "start_ingestion_job", {"ingestionJob": _job("STARTING")},
        {"knowledgeBaseId": KB, "dataSourceId": DS, "clientToken": ANY, "description": ANY},
    )
    job = client.start_ingestion_job()
    assert (job.job_id, job.status) == ("J1", "STARTING")


def test_conflict_maps_to_ingestion_in_progress(stubbed):
    client, stub = stubbed
    stub.add_client_error("start_ingestion_job", "ConflictException", http_status_code=409)
    with pytest.raises(IngestionInProgressError):
        client.start_ingestion_job()


def test_other_start_errors_map_to_bedrock_error(stubbed):
    client, stub = stubbed
    stub.add_client_error("start_ingestion_job", "AccessDeniedException", http_status_code=403)
    with pytest.raises(BedrockError):
        client.start_ingestion_job()


def test_get_ingestion_job_parses_statistics_and_reasons(stubbed):
    client, stub = stubbed
    stub.add_response(
        "get_ingestion_job",
        {"ingestionJob": _job(
            "COMPLETE", statistics={"numberOfDocumentsFailed": 2}, failureReasons=["bad pdf"]
        )},
        {"knowledgeBaseId": KB, "dataSourceId": DS, "ingestionJobId": "J1"},
    )
    job = client.get_ingestion_job("J1")
    assert job.status == "COMPLETE"
    assert job.documents_failed == 2
    assert job.failure_reasons == ("bad pdf",)


def test_get_ingestion_job_error_maps_to_bedrock_error(stubbed):
    client, stub = stubbed
    stub.add_client_error("get_ingestion_job", "ResourceNotFoundException", http_status_code=404)
    with pytest.raises(BedrockError):
        client.get_ingestion_job("J1")
