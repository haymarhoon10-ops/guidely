import json
from typing import Dict, List, Optional, Tuple
import faiss
import numpy as np
from backend.config import FAISS_INDEX_PATH, METADATA_PATH, ensure_directories


class VectorStore:
    def __init__(self):
        ensure_directories()
        self.dimension: Optional[int] = None
        self.index = None
        self.chunks: List[Dict] = []
        self.documents: Dict[str, Dict] = {}
        self.vectors: Optional[np.ndarray] = None
        self.load()

    def load(self):
        if METADATA_PATH.exists():
            try:
                data = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
                self.chunks = data.get("chunks", [])
                self.documents = data.get("documents", {})
                self.dimension = data.get("dimension")
            except Exception:
                self.chunks = []
                self.documents = {}
                self.dimension = None

        if FAISS_INDEX_PATH.exists() and self.chunks:
            try:
                self.index = faiss.read_index(str(FAISS_INDEX_PATH))
                self.dimension = self.index.d
                total = self.index.ntotal
                if total == len(self.chunks) and total > 0:
                    reconstructed = np.zeros((total, self.dimension), dtype=np.float32)
                    for i in range(total):
                        reconstructed[i] = self.index.reconstruct(i)
                    self.vectors = reconstructed
                else:
                    self.reset_memory()
            except Exception:
                self.reset_memory()
        else:
            self.index = None
            self.vectors = None

    def reset_memory(self):
        self.index = None
        self.vectors = None
        self.chunks = []
        self.documents = {}
        self.dimension = None

    def rebuild_index(self):
        if self.vectors is None or len(self.chunks) == 0:
            self.index = None
            self.vectors = None
            self.dimension = None
            return

        matrix = np.ascontiguousarray(self.vectors, dtype=np.float32)
        self.dimension = int(matrix.shape[1])
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(matrix)

    def persist(self) -> Dict:
        ensure_directories()
        if self.index is not None and self.index.ntotal > 0:
            faiss.write_index(self.index, str(FAISS_INDEX_PATH))
        elif FAISS_INDEX_PATH.exists():
            FAISS_INDEX_PATH.unlink()

        payload = {
            "dimension": self.dimension,
            "documents": self.documents,
            "chunks": self.chunks,
        }
        METADATA_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return {
            "persisted_vectors": len(self.chunks),
            "document_count": len(self.documents),
            "dimension": self.dimension or 0,
            "index_path": str(FAISS_INDEX_PATH),
        }

    def clear(self):
        self.reset_memory()
        self.persist()

    def upsert_document(
        self,
        doc_record: Dict,
        chunk_records: List[Dict],
        embeddings: List[List[float]],
    ):
        doc_id = doc_record["doc_id"]
        new_matrix = np.array(embeddings, dtype=np.float32)
        if new_matrix.ndim == 1:
            new_matrix = new_matrix.reshape(1, -1)

        new_dim = int(new_matrix.shape[1])
        if self.dimension is not None and self.dimension != new_dim:
            self.reset_memory()

        kept_chunks = []
        kept_indices = []
        for idx, chunk in enumerate(self.chunks):
            if chunk["doc_id"] != doc_id:
                kept_chunks.append(chunk)
                kept_indices.append(idx)

        if kept_indices and self.vectors is not None:
            kept_vectors = self.vectors[kept_indices]
            self.vectors = np.vstack([kept_vectors, new_matrix])
        else:
            self.vectors = new_matrix

        self.chunks = kept_chunks + chunk_records
        self.documents[doc_id] = doc_record
        self.rebuild_index()
        self.persist()

    def add_embedding_items(self, items: List[Dict]) -> Dict:
        if not items:
            return self.persist()

        embeddings = [item["embedding"] for item in items]
        new_matrix = np.array(embeddings, dtype=np.float32)
        new_dim = int(new_matrix.shape[1])

        if self.dimension is not None and self.dimension != new_dim:
            self.reset_memory()

        incoming_ids = {item["chunk_id"] for item in items}
        kept_chunks = []
        kept_indices = []
        for idx, chunk in enumerate(self.chunks):
            if chunk["chunk_id"] not in incoming_ids:
                kept_chunks.append(chunk)
                kept_indices.append(idx)

        new_chunks = []
        for item in items:
            chunk_copy = {
                "chunk_id": item["chunk_id"],
                "doc_id": item["doc_id"],
                "filename": item["filename"],
                "category": item.get("category", "General"),
                "tags": item.get("tags", []),
                "chunk_index": item["chunk_index"],
                "text": item["text"],
                "content_hash": item["content_hash"],
            }
            new_chunks.append(chunk_copy)

        if kept_indices and self.vectors is not None:
            self.vectors = np.vstack([self.vectors[kept_indices], new_matrix])
        else:
            self.vectors = new_matrix

        self.chunks = kept_chunks + new_chunks
        self.rebuild_index()
        return self.persist()

    def remove_document(self, doc_id: str) -> bool:
        existed = doc_id in self.documents
        if doc_id in self.documents:
            del self.documents[doc_id]

        kept_chunks = []
        kept_indices = []
        for idx, chunk in enumerate(self.chunks):
            if chunk["doc_id"] != doc_id:
                kept_chunks.append(chunk)
                kept_indices.append(idx)

        if kept_indices and self.vectors is not None:
            self.vectors = self.vectors[kept_indices]
        else:
            self.vectors = None

        self.chunks = kept_chunks
        self.rebuild_index()
        self.persist()
        return existed

    def search(
        self,
        query_vector: List[float],
        top_k: int = 3,
        category: Optional[str] = None,
    ) -> List[Tuple[Dict, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []

        q = np.array([query_vector], dtype=np.float32)
        if q.shape[1] != self.dimension:
            return []

        search_count = min(self.index.ntotal, max(top_k * 4, 12))
        scores, indices = self.index.search(q, search_count)

        results: List[Tuple[Dict, float]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]
            if category and category.lower() != "all":
                if chunk.get("category", "").lower() != category.lower():
                    continue
            results.append((chunk, float(score)))
            if len(results) >= top_k:
                break
        return results

    def list_embeddings_summary(self, limit: int = 50) -> Dict:
        items = []
        for idx, chunk in enumerate(self.chunks[:limit]):
            preview = []
            if self.vectors is not None and idx < len(self.vectors):
                preview = [round(float(v), 4) for v in self.vectors[idx][:6]]
            items.append({
                "chunk_id": chunk["chunk_id"],
                "doc_id": chunk["doc_id"],
                "filename": chunk["filename"],
                "category": chunk.get("category", "General"),
                "chunk_index": chunk["chunk_index"],
                "vector_preview": preview,
                "dimension": self.dimension or 0,
            })
        return {
            "total_vectors": len(self.chunks),
            "dimension": self.dimension or 0,
            "items": items,
        }


vector_store = VectorStore()
