import time
from fastapi import APIRouter, HTTPException
from fastapi.responses import PlainTextResponse
from backend.config import get_ai_provider, get_default_top_k, get_min_similarity_score
from backend.models.record import AskRequest, AskResponse, SourceReference
from backend.services.chunker import extract_highlight_terms
from backend.services.embedder import (
    MissingModelKeyError,
    ModelTimeoutError,
    embedding_service,
)
from backend.services.llm import generate_answer
from backend.services.metrics import metrics_service
from backend.services.vector_store import vector_store

router = APIRouter(tags=["search"])


def build_effective_query(question: str, history: list) -> str:
    words = question.split()
    if history and len(words) <= 5:
        previous_q = history[-1].question.strip()
        if previous_q:
            return f"{previous_q} {question}"
    return question


@router.post("/api/search/ask", response_model=AskResponse)
def ask_question(payload: AskRequest):
    start = time.perf_counter()
    question = payload.question.strip()

    if not question:
        metrics_service.record_error("empty_query", "", "Question cannot be empty.")
        raise HTTPException(
            status_code=400,
            detail="Please enter a question before searching.",
        )

    if len(vector_store.chunks) == 0:
        metrics_service.record_error("no_results_found", question, "Knowledge base is empty.")
        raise HTTPException(
            status_code=404,
            detail="No documents are indexed yet. Upload documents or run re-indexing in Admin.",
        )

    effective_query = build_effective_query(question, payload.history)

    try:
        query_vector, cache_hit = embedding_service.embed_query(effective_query)
        metrics_service.record_embedding_stats(1 if cache_hit else 0, 0 if cache_hit else 1)
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", question, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", question, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", question, str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to embed query: {exc}")

    top_k = payload.top_k if payload.top_k else get_default_top_k()
    top_k = max(1, min(top_k, 10))
    matches = vector_store.search(query_vector, top_k=top_k, category=payload.category)
    min_score = get_min_similarity_score()
    filtered = [(chunk, score) for chunk, score in matches if score >= min_score]

    if not filtered:
        metrics_service.record_error("no_results_found", question, "No matching documents found.")
        raise HTTPException(
            status_code=404,
            detail="No relevant information was found in the indexed documents for your question.",
        )

    history_dicts = [turn.model_dump() for turn in payload.history]
    try:
        answer_text = generate_answer(question, filtered, history=history_dicts)
    except MissingModelKeyError as exc:
        metrics_service.record_error("missing_model_key", question, str(exc))
        raise HTTPException(status_code=503, detail=str(exc))
    except ModelTimeoutError as exc:
        metrics_service.record_error("model_timeout", question, str(exc))
        raise HTTPException(status_code=504, detail=str(exc))
    except Exception as exc:
        metrics_service.record_error("other", question, str(exc))
        raise HTTPException(status_code=500, detail=f"Failed to generate answer: {exc}")

    sources = []
    source_names = []
    for chunk, score in filtered:
        source_names.append(f"{chunk['filename']}#{chunk['chunk_index']}")
        sources.append(
            SourceReference(
                doc_id=chunk["doc_id"],
                filename=chunk["filename"],
                category=chunk.get("category", "General"),
                chunk_id=chunk["chunk_id"],
                chunk_index=chunk["chunk_index"],
                score=round(score, 4),
                snippet=chunk["text"],
                highlighted_terms=extract_highlight_terms(effective_query, chunk["text"]),
            )
        )

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    provider = get_ai_provider()
    metrics_service.record_query(
        question=question,
        latency_ms=latency_ms,
        cache_hit=cache_hit,
        provider=provider,
        sources=source_names,
    )

    return AskResponse(
        question=question,
        answer=answer_text,
        sources=sources,
        latency_ms=latency_ms,
        cache_hit=cache_hit,
        provider=provider,
    )


@router.get("/api/logs/export")
def export_query_logs():
    csv_data = metrics_service.export_logs_csv()
    return PlainTextResponse(
        content=csv_data,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=guidely-query-logs.csv"},
    )
