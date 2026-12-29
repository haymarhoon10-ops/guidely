import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from backend.config import SAMPLE_DOCS_DIR, UPLOADS_DIR, ensure_directories
from backend.services.chunker import chunk_text
from backend.services.embedder import embedding_service
from backend.services.metrics import metrics_service
from backend.services.parser import (
    SUPPORTED_EXTENSIONS,
    compute_text_hash,
    infer_category,
    infer_tags,
    parse_file_bytes,
    parse_file_path,
)
from backend.services.vector_store import vector_store


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "_", base)
    return cleaned or "document.txt"


def make_doc_id(source_type: str, filename: str) -> str:
    return f"{source_type}__{sanitize_filename(filename)}"


def resolve_doc_path(doc_record: Dict) -> Path:
    source_type = doc_record.get("source_type", "upload")
    filename = doc_record["filename"]
    if source_type == "sample":
        return SAMPLE_DOCS_DIR / filename
    return UPLOADS_DIR / filename


def list_documents() -> List[Dict]:
    docs = list(vector_store.documents.values())
    docs.sort(key=lambda item: item.get("filename", "").lower())
    return docs


def get_categories() -> List[str]:
    categories = sorted(
        {doc.get("category", "General") for doc in vector_store.documents.values()}
    )
    return categories


def index_document(
    filename: str,
    text: str,
    source_type: str = "upload",
    category: Optional[str] = None,
    tags: Optional[List[str]] = None,
    force: bool = False,
) -> Dict:
    clean_name = sanitize_filename(filename)
    doc_id = make_doc_id(source_type, clean_name)
    content_hash = compute_text_hash(text)
    existing = vector_store.documents.get(doc_id)

    final_category = category or (existing.get("category") if existing else infer_category(clean_name))
    final_tags = tags if tags is not None else (existing.get("tags") if existing else infer_tags(clean_name))

    has_chunks = any(c["doc_id"] == doc_id for c in vector_store.chunks)
    if (
        not force
        and existing
        and has_chunks
        and existing.get("content_hash") == content_hash
        and existing.get("category") == final_category
        and existing.get("tags") == final_tags
    ):
        chunk_count = existing.get("chunk_count", 0)
        return {
            "document": existing,
            "skipped": True,
            "chunks_created": chunk_count,
            "cache_hits": chunk_count,
            "new_embeddings": 0,
        }

    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("Document contains no indexable text.")

    embeddings, cache_hits, cache_misses = embedding_service.embed_texts(chunks)
    metrics_service.record_embedding_stats(cache_hits, cache_misses)

    chunk_records = []
    for idx, chunk_body in enumerate(chunks):
        chunk_records.append(
            {
                "chunk_id": f"{doc_id}__chunk_{idx}",
                "doc_id": doc_id,
                "filename": clean_name,
                "category": final_category,
                "tags": final_tags,
                "chunk_index": idx,
                "text": chunk_body,
                "content_hash": compute_text_hash(chunk_body),
            }
        )

    doc_record = {
        "doc_id": doc_id,
        "filename": clean_name,
        "category": final_category,
        "tags": final_tags,
        "content_hash": content_hash,
        "chunk_count": len(chunk_records),
        "char_count": len(text),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source_type": source_type,
    }

    vector_store.upsert_document(doc_record, chunk_records, embeddings)

    return {
        "document": doc_record,
        "skipped": False,
        "chunks_created": len(chunk_records),
        "cache_hits": cache_hits,
        "new_embeddings": cache_misses,
    }


def upload_document(
    filename: str,
    raw_bytes: bytes,
    category: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Dict:
    ensure_directories()
    clean_name = sanitize_filename(filename)
    text = parse_file_bytes(clean_name, raw_bytes)
    target_path = UPLOADS_DIR / clean_name
    target_path.write_bytes(raw_bytes)
    return index_document(
        filename=clean_name,
        text=text,
        source_type="upload",
        category=category,
        tags=tags,
    )


def create_text_document(
    filename: str,
    content: str,
    category: str = "General",
    tags: Optional[List[str]] = None,
) -> Dict:
    ensure_directories()
    clean_name = sanitize_filename(filename)
    if Path(clean_name).suffix.lower() not in {".txt", ".md"}:
        clean_name = f"{clean_name}.txt"

    cleaned_content = content.strip()
    if not cleaned_content:
        raise ValueError("Document content cannot be empty.")

    target_path = UPLOADS_DIR / clean_name
    target_path.write_text(cleaned_content, encoding="utf-8")
    return index_document(
        filename=clean_name,
        text=cleaned_content,
        source_type="upload",
        category=category,
        tags=tags or infer_tags(clean_name),
    )


def get_document_detail(doc_id: str) -> Dict:
    doc_record = vector_store.documents.get(doc_id)
    if not doc_record:
        raise FileNotFoundError(f"Document '{doc_id}' not found.")

    file_path = resolve_doc_path(doc_record)
    if file_path.exists():
        content = parse_file_path(file_path)
    else:
        doc_chunks = [c for c in vector_store.chunks if c["doc_id"] == doc_id]
        doc_chunks.sort(key=lambda item: item["chunk_index"])
        content = "\n\n".join(c["text"] for c in doc_chunks)

    return {
        "document": doc_record,
        "content": content,
    }


def update_document(
    doc_id: str,
    content: str,
    category: Optional[str] = None,
    tags: Optional[List[str]] = None,
) -> Dict:
    doc_record = vector_store.documents.get(doc_id)
    if not doc_record:
        raise FileNotFoundError(f"Document '{doc_id}' not found.")

    cleaned_content = content.strip()
    if not cleaned_content:
        raise ValueError("Document content cannot be empty.")

    file_path = resolve_doc_path(doc_record)
    if file_path.suffix.lower() == ".pdf":
        raise ValueError("Direct text editing is not supported for PDF files. Upload a replacement file instead.")

    file_path.parent.mkdir(parents=True, exist_ok=True)
    file_path.write_text(cleaned_content, encoding="utf-8")

    return index_document(
        filename=doc_record["filename"],
        text=cleaned_content,
        source_type=doc_record.get("source_type", "upload"),
        category=category if category is not None else doc_record.get("category"),
        tags=tags if tags is not None else doc_record.get("tags"),
    )


def delete_document(doc_id: str) -> bool:
    doc_record = vector_store.documents.get(doc_id)
    if not doc_record:
        return False

    file_path = resolve_doc_path(doc_record)
    if doc_record.get("source_type") == "upload" and file_path.exists():
        file_path.unlink()

    return vector_store.remove_document(doc_id)


def reindex_all(force: bool = False) -> Dict:
    ensure_directories()
    start = time.perf_counter()

    discovered_ids = set()
    files_indexed = 0
    files_skipped = 0
    total_chunks = 0
    total_cache_hits = 0
    total_new_embeddings = 0
    errors = []

    sources = [
        ("sample", SAMPLE_DOCS_DIR),
        ("upload", UPLOADS_DIR),
    ]

    for source_type, folder in sources:
        if not folder.exists():
            continue
        for file_path in sorted(folder.iterdir()):
            if not file_path.is_file():
                continue
            if file_path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue

            doc_id = make_doc_id(source_type, file_path.name)
            discovered_ids.add(doc_id)
            try:
                text = parse_file_path(file_path)
                result = index_document(
                    filename=file_path.name,
                    text=text,
                    source_type=source_type,
                    force=force,
                )
                if result["skipped"]:
                    files_skipped += 1
                else:
                    files_indexed += 1
                total_chunks += result["chunks_created"]
                total_cache_hits += result["cache_hits"]
                total_new_embeddings += result["new_embeddings"]
            except ValueError as exc:
                metrics_service.record_error("corrupted_file", file_path.name, str(exc))
                errors.append({"filename": file_path.name, "error": str(exc)})

    stale_ids = [
        doc_id
        for doc_id in list(vector_store.documents.keys())
        if doc_id not in discovered_ids
    ]
    for stale_id in stale_ids:
        vector_store.remove_document(stale_id)

    duration_ms = round((time.perf_counter() - start) * 1000.0, 2)
    metrics_service.record_indexing_run(
        files_indexed=files_indexed,
        files_skipped=files_skipped,
        chunks_created=total_chunks,
        cache_hits=total_cache_hits,
        new_embeddings=total_new_embeddings,
        duration_ms=duration_ms,
    )

    return {
        "files_indexed": files_indexed,
        "files_skipped": files_skipped,
        "total_documents": len(vector_store.documents),
        "total_chunks": len(vector_store.chunks),
        "cache_hits": total_cache_hits,
        "new_embeddings": total_new_embeddings,
        "duration_ms": duration_ms,
        "errors": errors,
    }
