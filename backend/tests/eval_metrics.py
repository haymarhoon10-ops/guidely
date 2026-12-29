import os
import json
import numpy as np

os.environ["AI_PROVIDER"] = "local"

from fastapi.testclient import TestClient
from backend.main import app
from backend.services.metrics import metrics_service

EVAL_QUERIES = [
    ("Which days are in-office under the hybrid work policy?", "policy.txt", "Tuesdays and Thursdays"),
    ("How many days of Paid Time Off do full-time employees receive?", "policy.txt", "22 days"),
    ("What is the home office stipend for new hires?", "policy.txt", "$800"),
    ("How long must passwords be and where should they be stored?", "policy.txt", "14 characters"),
    ("How do I reset my Okta SSO or VPN password?", "faq.txt", "id.guidely.internal"),
    ("What is the Enterprise Severity 1 SLA response time?", "faq.txt", "15-minute"),
    ("How do customers rotate their API keys without downtime?", "faq.txt", "24-hour overlap"),
    ("What is the default Business API rate limit?", "faq.txt", "600 requests per minute"),
    ("Which local development tools must new engineers install?", "guide.txt", "Python 3.11"),
    ("How many approving reviews does a pull request require?", "guide.txt", "CODEOWNER"),
    ("How do you declare a SEV-1 or SEV-2 incident in Slack?", "incident-response.txt", "/incident start"),
    ("How soon must a blameless postmortem be published after an incident?", "incident-response.txt", "48 hours"),
    ("What is the annual learning and development stipend?", "benefits-expenses.txt", "$1,500"),
    ("What is the hotel cap per night in high-cost metro cities?", "benefits-expenses.txt", "$350"),
    ("When are standard production releases scheduled and are Fridays allowed?", "deployment-guide.md", "Monday through Thursday"),
]


def run_evaluation():
    with TestClient(app) as client:
        first_index = client.post("/api/documents/reindex?force=true").json()
        second_index = client.post("/api/documents/reindex?force=false").json()

        retrieval_hits = 0
        reference_coverage = 0
        snippet_aligned = 0

        for question, expected_file, expected_phrase in EVAL_QUERIES:
            resp = client.post("/api/search/ask", json={"question": question, "top_k": 3})
            assert resp.status_code == 200, f"Failed query: {question} -> {resp.text}"
            data = resp.json()
            sources = data["sources"]

            if any(s["filename"] == expected_file and expected_phrase.lower() in s["snippet"].lower() for s in sources):
                retrieval_hits += 1

            if len(sources) >= 1 and any(s["filename"] == expected_file for s in sources):
                reference_coverage += 1

            if sources and expected_phrase.lower() in sources[0]["snippet"].lower():
                snippet_aligned += 1

        warm_latencies = []
        warm_cache_hits = 0
        before_new = metrics_service.embedding_new_generated
        for question, _, _ in EVAL_QUERIES:
            resp = client.post("/api/search/ask", json={"question": question, "top_k": 3})
            data = resp.json()
            warm_latencies.append(data["latency_ms"])
            if data["cache_hit"]:
                warm_cache_hits += 1
        new_during_warm = metrics_service.embedding_new_generated - before_new

        empty_status = client.post("/api/search/ask", json={"question": ""}).status_code
        corrupted_status = client.post(
            "/api/documents/upload",
            files={"file": ("bad.txt", b"\x00\xffbad", "text/plain")},
        ).status_code
        no_res_status = client.post(
            "/api/search/ask",
            json={"question": "zxqjv purple elephant moonbeam spaceship"},
        ).status_code

        os.environ["AI_PROVIDER"] = "openai"
        os.environ["OPENAI_API_KEY"] = ""
        missing_key_status = client.post(
            "/api/search/ask",
            json={"question": "What is the PTO policy?"},
        ).status_code
        os.environ["AI_PROVIDER"] = "local"

        summary = {
            "total_eval_queries": len(EVAL_QUERIES),
            "retrieval_at_3_percent": round((retrieval_hits / len(EVAL_QUERIES)) * 100, 1),
            "answer_reference_coverage_percent": round((reference_coverage / len(EVAL_QUERIES)) * 100, 1),
            "top1_source_precision_percent": round((snippet_aligned / len(EVAL_QUERIES)) * 100, 1),
            "warm_latency_median_ms": round(float(np.percentile(warm_latencies, 50)), 2),
            "warm_latency_p95_ms": round(float(np.percentile(warm_latencies, 95)), 2),
            "warm_cache_hit_rate_percent": round((warm_cache_hits / len(EVAL_QUERIES)) * 100, 1),
            "new_embeddings_on_repeat": new_during_warm,
            "initial_indexing": first_index,
            "repeat_indexing": second_index,
            "failure_statuses": {
                "empty_query": empty_status,
                "missing_model_key": missing_key_status,
                "corrupted_file": corrupted_status,
                "no_results_found": no_res_status,
            },
        }
        print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    run_evaluation()
