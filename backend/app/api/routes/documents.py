from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status

from app.api.deps import get_document_service, get_settings_dep
from app.core.config import Settings
from app.core.errors import FileTooLargeError
from app.schemas.document import DocumentList, DocumentOut
from app.services.document_service import DocumentService

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(..., description="PDF file"),
    settings: Settings = Depends(get_settings_dep),
    service: DocumentService = Depends(get_document_service),
) -> DocumentOut:
    # Read at most limit+1 bytes so oversized uploads are rejected without buffering them fully.
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise FileTooLargeError(f"File exceeds the maximum size of {settings.max_upload_mb} MB.")
    doc = service.upload(file.filename, data)
    return DocumentOut.model_validate(doc)


@router.get("", response_model=DocumentList)
def list_documents(service: DocumentService = Depends(get_document_service)) -> DocumentList:
    docs = service.list()
    return DocumentList(items=[DocumentOut.model_validate(d) for d in docs], total=len(docs))


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str, service: DocumentService = Depends(get_document_service)
) -> DocumentOut:
    return DocumentOut.model_validate(service.get(document_id))


@router.get("/{document_id}/status", response_model=DocumentOut)
def get_document_status(
    document_id: str, service: DocumentService = Depends(get_document_service)
) -> DocumentOut:
    """Refresh indexing status from Bedrock (poll until READY or FAILED)."""
    return DocumentOut.model_validate(service.refresh_status(document_id))


@router.post(
    "/{document_id}/reindex", response_model=DocumentOut, status_code=status.HTTP_202_ACCEPTED
)
def reindex_document(
    document_id: str, service: DocumentService = Depends(get_document_service)
) -> DocumentOut:
    return DocumentOut.model_validate(service.reindex(document_id))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: str, service: DocumentService = Depends(get_document_service)
) -> Response:
    service.delete(document_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
