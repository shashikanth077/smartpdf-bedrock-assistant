---
name: bedrock-rag
description: Reference and conventions for Amazon Bedrock Knowledge Base ingestion and RetrieveAndGenerate in SmartPDF (boto3 bedrock-agent / bedrock-agent-runtime, document-scoped filters, citations with page numbers). Use for Phase 2/3/5 AI work.
---

# Bedrock RAG conventions

## Clients
- `boto3.client("bedrock-agent")` – control plane: `start_ingestion_job(knowledgeBaseId,
  dataSourceId, clientToken?)`, `get_ingestion_job(knowledgeBaseId, dataSourceId,
  ingestionJobId)`. Job status: `STARTING | IN_PROGRESS | COMPLETE | FAILED | STOPPING | STOPPED`.
  Only one job per data source may run → `ConflictException`: retry with back-off / queue.
- `boto3.client("bedrock-agent-runtime")` – `retrieve_and_generate` / `retrieve`.
- Configure `botocore.config.Config(retries={"mode": "adaptive", "max_attempts": 5})`.

## Status mapping
| Bedrock job | Document status |
|---|---|
| STARTING, IN_PROGRESS | INDEXING |
| COMPLETE | READY (check `statistics.numberOfDocumentsFailed == 0`) |
| FAILED, STOPPED | FAILED (store `failureReasons`) |

## Document-scoped retrieval (mandatory)
```python
client.retrieve_and_generate(
    input={"text": question},
    sessionId=session_id,              # omit on first turn
    retrieveAndGenerateConfiguration={
        "type": "KNOWLEDGE_BASE",
        "knowledgeBaseConfiguration": {
            "knowledgeBaseId": settings.bedrock_kb_id,
            "modelArn": settings.bedrock_model_arn,
            "retrievalConfiguration": {"vectorSearchConfiguration": {
                "numberOfResults": 8,
                "filter": {"equals": {"key": "x-amz-bedrock-kb-source-uri",
                                      "value": f"s3://{bucket}/{doc.s3_key}"}},
            }},
            "generationConfiguration": {"promptTemplate": {"textPromptTemplate": TEMPLATE}},
        },
    },
)
```
`TEMPLATE` must contain `$search_results$`, `$output_format_instructions$` (needed for
citations) and `$query$`, and instruct the model to answer only from the results and say when
the answer is not in the document. Implemented in `backend/app/clients/bedrock_rag_client.py`.
If Bedrock rejects a stale `sessionId` (ValidationException / ResourceNotFoundException), retry
once without it.

## Citations
`response["citations"][*]["retrievedReferences"][*]`:
- `content.text` → excerpt (truncate to 300 chars)
- `location.s3Location.uri` → source_uri
- `metadata["x-amz-bedrock-kb-document-page-number"]` → page (float → int, 1-based)
De-duplicate by (page, excerpt).

## Testing
Use `botocore.stub.Stubber` on the real client objects (moto does not cover Bedrock KB).
Never call real AWS from tests.
