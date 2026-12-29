import csv
import io
import json
from datetime import datetime, timezone
from typing import Dict, List
import numpy as np
from backend.config import METRICS_PATH, QUERY_LOGS_PATH, ensure_directories


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class MetricsService:
    def __init__(self):
        ensure_directories()
        self.latencies_ms: List[float] = []
        self.total_queries: int = 0
        self.embedding_cache_hits: int = 0
        self.embedding_new_generated: int = 0
        self.query_cache_hits: int = 0
        self.query_cache_misses: int = 0
        self.error_counts: Dict[str, int] = {
            "empty_query": 0,
            "missing_model_key": 0,
            "corrupted_file": 0,
            "no_results_found": 0,
            "model_timeout": 0,
            "other": 0,
        }
        self.indexing_runs: List[Dict] = []
        self.load()

    def load(self):
        if not METRICS_PATH.exists():
            return
        try:
            data = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
            self.latencies_ms = data.get("latencies_ms", [])
            self.total_queries = data.get("total_queries", 0)
            self.embedding_cache_hits = data.get("embedding_cache_hits", 0)
            self.embedding_new_generated = data.get("embedding_new_generated", 0)
            self.query_cache_hits = data.get("query_cache_hits", 0)
            self.query_cache_misses = data.get("query_cache_misses", 0)
            saved_errors = data.get("error_counts", {})
            for key in self.error_counts:
                self.error_counts[key] = int(saved_errors.get(key, 0))
            self.indexing_runs = data.get("indexing_runs", [])
        except Exception:
            pass

    def save(self):
        ensure_directories()
        payload = {
            "latencies_ms": self.latencies_ms[-500:],
            "total_queries": self.total_queries,
            "embedding_cache_hits": self.embedding_cache_hits,
            "embedding_new_generated": self.embedding_new_generated,
            "query_cache_hits": self.query_cache_hits,
            "query_cache_misses": self.query_cache_misses,
            "error_counts": self.error_counts,
            "indexing_runs": self.indexing_runs[-50:],
        }
        METRICS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def record_embedding_stats(self, hits: int, misses: int):
        self.embedding_cache_hits += int(hits)
        self.embedding_new_generated += int(misses)
        self.save()

    def record_error(self, error_type: str, question: str = "", message: str = ""):
        bucket = error_type if error_type in self.error_counts else "other"
        self.error_counts[bucket] += 1
        self.save()
        self.append_query_log(
            {
                "timestamp": utc_now_iso(),
                "question": question,
                "latency_ms": 0.0,
                "cache_hit": False,
                "provider": "",
                "status": "error",
                "retrieved_sources": [],
                "error_type": bucket,
                "error_message": message,
            }
        )

    def record_query(
        self,
        question: str,
        latency_ms: float,
        cache_hit: bool,
        provider: str,
        sources: List[str],
    ):
        self.total_queries += 1
        self.latencies_ms.append(round(float(latency_ms), 2))
        if cache_hit:
            self.query_cache_hits += 1
        else:
            self.query_cache_misses += 1
        self.save()
        self.append_query_log(
            {
                "timestamp": utc_now_iso(),
                "question": question,
                "latency_ms": round(float(latency_ms), 2),
                "cache_hit": cache_hit,
                "provider": provider,
                "status": "ok",
                "retrieved_sources": sources,
                "error_type": "",
                "error_message": "",
            }
        )

    def record_indexing_run(
        self,
        files_indexed: int,
        files_skipped: int,
        chunks_created: int,
        cache_hits: int,
        new_embeddings: int,
        duration_ms: float,
    ):
        self.indexing_runs.append(
            {
                "timestamp": utc_now_iso(),
                "files_indexed": files_indexed,
                "files_skipped": files_skipped,
                "chunks_created": chunks_created,
                "cache_hits": cache_hits,
                "new_embeddings": new_embeddings,
                "duration_ms": round(float(duration_ms), 2),
            }
        )
        self.save()

    def append_query_log(self, entry: Dict):
        ensure_directories()
        with QUERY_LOGS_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")

    def get_summary(self, doc_count: int, chunk_count: int) -> Dict:
        if self.latencies_ms:
            arr = np.array(self.latencies_ms, dtype=np.float64)
            median_ms = round(float(np.percentile(arr, 50)), 2)
            p95_ms = round(float(np.percentile(arr, 95)), 2)
        else:
            median_ms = 0.0
            p95_ms = 0.0

        total_embed_ops = self.embedding_cache_hits + self.embedding_new_generated
        embed_hit_rate = (
            round((self.embedding_cache_hits / total_embed_ops) * 100.0, 2)
            if total_embed_ops > 0
            else 0.0
        )

        total_query_ops = self.query_cache_hits + self.query_cache_misses
        query_hit_rate = (
            round((self.query_cache_hits / total_query_ops) * 100.0, 2)
            if total_query_ops > 0
            else 0.0
        )

        return {
            "documents_count": doc_count,
            "chunks_count": chunk_count,
            "queries_served": self.total_queries,
            "latency": {
                "median_ms": median_ms,
                "p95_ms": p95_ms,
                "samples": len(self.latencies_ms),
            },
            "embedding_cache": {
                "cache_hits": self.embedding_cache_hits,
                "new_embeddings_generated": self.embedding_new_generated,
                "hit_rate_percent": embed_hit_rate,
                "query_cache_hits": self.query_cache_hits,
                "query_cache_misses": self.query_cache_misses,
                "query_hit_rate_percent": query_hit_rate,
            },
            "error_counts": self.error_counts,
            "recent_indexing_runs": self.indexing_runs[-10:],
        }

    def export_logs_csv(self) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "timestamp",
                "question",
                "latency_ms",
                "cache_hit",
                "provider",
                "status",
                "retrieved_sources",
                "error_type",
            ]
        )
        if QUERY_LOGS_PATH.exists():
            for line in QUERY_LOGS_PATH.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                writer.writerow(
                    [
                        row.get("timestamp", ""),
                        row.get("question", ""),
                        row.get("latency_ms", 0.0),
                        row.get("cache_hit", False),
                        row.get("provider", ""),
                        row.get("status", ""),
                        "; ".join(row.get("retrieved_sources", [])),
                        row.get("error_type", ""),
                    ]
                )
        return output.getvalue()


metrics_service = MetricsService()
