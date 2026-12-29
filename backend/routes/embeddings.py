from fastapi import APIRouter, Depends, HTTPException, Query
from backend.config import get_min_similarity_score
from backend.models.record import EmbeddingPersistRequest, EmbeddingSearchRequest
from backend.services.auth import require_admin
from backend.services.chunker import extract_highlight_terms
from backend.services.embedder import (
    MissingModelKeyError,
    ModelTimeoutError,
    embedding_service,
)
from backend.services.metrics import metrics_service
from backend.services.vector_store import vector_store

router = APIRouter(prefix="/api/embeddings", tags=["embeddings"])


@router.get("")
def list_stored_embeddings(limit: int = Query(default=50, ge=1, le=500)):
    return vector_store.list_embeddings_summary(limit=limit)


@router.post("/persist")
def persist_embeddings(
    payload: EmbeddingPersistRequest = None,
    _=Depends(require_admin),
):
    try:
        if payload and payload.items:
            raw_items = [item.model_dump() for item in payload.items]
            result = vector_store.add_embedding_items(raw_items)
        else:
            result = vector_store.persist()
        return {
            "status": "persisted",
            **result,
        }
    except Exception as exc:
        metrics_service.record_error("other", "persist_embeddings", str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to persist embeddings: {exc}")


@router.post("/search")
def search_embeddings(payload: EmbeddingSearchRequest):
    question = payload.query.strip()
    if not question:
        metrics_service.record_error("empty_query", "", "Search query cannot be empty.")
        raise HTTPException(status_code=400, detail="Search query cannot be empty.")

    if len(vector_store.chunks) == 0:
        metrics_service.record_error("no_results_found", question, "No documents indexed yet.")
        raise HTTPException(
            status_code=404,
            detail="No documents are indexed yet. Upload or index sample docs first.",
        )

    try:
        query_vector, cache_hit = embedding_service.embed_query(question)
        metrics_service.record_embedding_stats(1 if cache_hit else 0, 0 if cache_hit else 1)
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", question, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", question, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", question, str(exc))
        raise HTTPException(status_code=500, detail=f"Embedding search failed: {exc}")

    top_k = max(1, min(payload.top_k, 10))
    matches = vector_store.search(query_vector, top_k=top_k, category=payload.category)
    min_score = get_min_similarity_score()
    filtered = [(chunk, score) for chunk, score in matches if score >= min_score]

    if not filtered:
        metrics_service.record_error("no_results_found", question, "No matching chunks found.")
        raise HTTPException(
            status_code=404,
            detail="No relevant passages found for that query.",
        )

    results = []
    for chunk, score in filtered:
        results.append(
            {
                "doc_id": chunk["doc_id"],
                "filename": chunk["filename"],
                "category": chunk.get("category", "General"),
                "chunk_id": chunk["chunk_id"],
                "chunk_index": chunk["chunk_index"],
                "score": round(score, 4),
                "snippet": chunk["text"],
                "highlighted_terms": extract_highlight_terms(question, chunk["text"]),
            }
        )

    return {
        "query": question,
        "cache_hit": cache_hit,
        "results": results,
    }
