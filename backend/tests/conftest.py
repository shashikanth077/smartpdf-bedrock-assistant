import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

from app.core.config import Settings
from app.main import create_app

BUCKET = "smartpdf-test-bucket"
PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture(autouse=True)
def _aws_env(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        _env_file=None,
        s3_bucket=BUCKET,
        s3_prefix="documents",
        max_upload_mb=1,
        database_path=str(tmp_path / "test.db"),
    )


@pytest.fixture
def s3():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield client


@pytest.fixture
def app(settings, s3):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def pdf_bytes() -> bytes:
    return PDF_BYTES


class FakeKnowledgeBase:
    """Scriptable stand-in for BedrockKnowledgeBaseClient (no AWS calls)."""

    def __init__(self):
        from app.clients.bedrock_kb_client import IngestionJob

        self._job_cls = IngestionJob
        self.busy = False          # next start raises IngestionInProgressError
        self.fail_start = False    # next start raises BedrockError
        self.job_status = "IN_PROGRESS"
        self.documents_failed = 0
        self.failure_reasons: tuple[str, ...] = ()
        self.starts = 0

    def start_ingestion_job(self):
        from app.core.errors import BedrockError, IngestionInProgressError

        if self.busy:
            raise IngestionInProgressError()
        if self.fail_start:
            raise BedrockError()
        self.starts += 1
        return self._job_cls(job_id=f"job-{self.starts}", status="STARTING")

    def get_ingestion_job(self, job_id):
        return self._job_cls(
            job_id=job_id,
            status=self.job_status,
            documents_failed=self.documents_failed,
            failure_reasons=self.failure_reasons,
        )


@pytest.fixture
def kb() -> FakeKnowledgeBase:
    return FakeKnowledgeBase()


@pytest.fixture
def kb_client(settings, s3, kb):
    """Client for an app wired to the fake Knowledge Base."""
    with TestClient(create_app(settings, kb_client=kb)) as c:
        yield c


class FakeRag:
    """Stand-in for BedrockRagClient: records calls, returns a canned grounded answer."""

    def __init__(self):
        self.calls: list[tuple[str, str, str | None]] = []
        self.overrides: list[dict] = []
        self.fail = False

    def ask(self, question, source_uri, session_id=None, **overrides):
        from app.clients.bedrock_rag_client import RagAnswer
        from app.core.errors import BedrockError
        from app.schemas.chat import Citation

        if self.fail:
            raise BedrockError()
        self.calls.append((question, source_uri, session_id))
        self.overrides.append(overrides)
        return RagAnswer(
            answer="Machine learning lets computers learn patterns from data.",
            session_id=session_id or "sess-1",
            citations=[Citation(page=4, excerpt="Machine learning is…", source_uri=source_uri)],
        )


@pytest.fixture
def rag() -> FakeRag:
    return FakeRag()


@pytest.fixture
def chat_client(settings, s3, kb, rag):
    """App wired to the fake Knowledge Base and fake RAG client."""
    with TestClient(create_app(settings, kb_client=kb, rag_client=rag)) as c:
        yield c
