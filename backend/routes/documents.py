from typing import Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from backend.models.record import DocumentCreateRequest, DocumentUpdateRequest
from backend.services.auth import require_admin
from backend.services.doc_manager import (
    create_text_document,
    delete_document,
    get_categories,
    get_document_detail,
    list_documents,
    reindex_all,
    update_document,
    upload_document,
)
from backend.services.embedder import MissingModelKeyError, ModelTimeoutError
from backend.services.metrics import metrics_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


def parse_tags_string(raw_tags: Optional[str]) -> Optional[list]:
    if raw_tags is None:
        return None
    parts = [item.strip() for item in raw_tags.split(",") if item.strip()]
    return parts


@router.get("")
def get_all_documents():
    return {
        "documents": list_documents(),
        "categories": get_categories(),
    }


@router.get("/{doc_id}")
def get_single_document(doc_id: str):
    try:
        return get_document_detail(doc_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/upload")
async def upload_new_document(
    file: UploadFile = File(...),
    category: Optional[str] = Form(default=None),
    tags: Optional[str] = Form(default=None),
    _=Depends(require_admin),
):
    if not file or not file.filename:
        metrics_service.record_error("corrupted_file", "", "No file provided.")
        raise HTTPException(status_code=400, detail="Please choose a file to upload.")

    raw_bytes = await file.read()
    try:
        result = upload_document(
            filename=file.filename,
            raw_bytes=raw_bytes,
            category=category.strip() if category and category.strip() else None,
            tags=parse_tags_string(tags),
        )
        return result
    except ValueError as exc:
        metrics_service.record_error("corrupted_file", file.filename, str(exc))
        raise HTTPException(status_code=400, detail=str(exc))
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", file.filename, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", file.filename, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", file.filename, str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to upload document: {exc}")


@router.post("/create")
def create_document(
    payload: DocumentCreateRequest,
    _=Depends(require_admin),
):
    try:
        return create_text_document(
            filename=payload.filename,
            content=payload.content,
            category=payload.category,
            tags=payload.tags,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", payload.filename, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", payload.filename, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", payload.filename, str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to create document: {exc}")


@router.put("/{doc_id}")
def edit_document(
    doc_id: str,
    payload: DocumentUpdateRequest,
    _=Depends(require_admin),
):
    try:
        return update_document(
            doc_id=doc_id,
            content=payload.content,
            category=payload.category,
            tags=payload.tags,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", doc_id, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", doc_id, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", doc_id, str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to update document: {exc}")


@router.delete("/{doc_id}")
def remove_document(doc_id: str, _=Depends(require_admin)):
    deleted = delete_document(doc_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    return {"deleted": True, "doc_id": doc_id}


@router.post("/reindex")
def trigger_reindex(
    force: bool = Query(default=False),
    _=Depends(require_admin),
):
    try:
        return reindex_all(force=force)
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", "reindex", str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", "reindex", str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", "reindex", str(exc))
        raise HTTPException(status_code=500, detail=f"Re-indexing failed: {exc}")
