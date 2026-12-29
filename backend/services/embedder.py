import hashlib
import json
import math
import re
from typing import Dict, List, Tuple
import numpy as np
from openai import APITimeoutError, OpenAI
from backend.config import (
    EMBEDDING_CACHE_PATH,
    ensure_directories,
    get_ai_provider,
    get_embedding_model,
    get_openai_api_key,
    get_request_timeout,
)

LOCAL_EMBEDDING_DIM = 512

LOCAL_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "is", "it", "me", "my", "of",
    "on", "or", "our", "should", "that", "the", "their", "them", "they",
    "this", "to", "us", "was", "we", "what", "when", "where", "which",
    "who", "why", "will", "with", "you", "your",
}


class MissingModelKeyError(Exception):
    pass


class ModelTimeoutError(Exception):
    pass


def normalize_vector(vec: List[float]) -> List[float]:
    arr = np.array(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0.0:
        arr = arr / norm
    return arr.tolist()


def simple_stem(word: str) -> str:
    if len(word) > 5 and word.endswith("ing"):
        return word[:-3]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("ed"):
        return word[:-2]
    if len(word) > 4 and word.endswith("es"):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def compute_local_embedding(text: str) -> List[float]:
    vec = np.zeros(LOCAL_EMBEDDING_DIM, dtype=np.float32)
    tokens = re.findall(r"[a-zA-Z0-9]+", text.lower())
    filtered = [simple_stem(t) for t in tokens if len(t) > 1 and t not in LOCAL_STOP_WORDS]
    if not filtered:
        filtered = [t for t in tokens if t]

    features = []
    for token in filtered:
        features.append((f"w:{token}", 2.0))
        if len(token) >= 4:
            for i in range(len(token) - 3):
                features.append((f"c:{token[i:i + 4]}", 0.6))

    for i in range(len(filtered) - 1):
        features.append((f"b:{filtered[i]}_{filtered[i + 1]}", 1.5))

    for feat, weight in features:
        digest = hashlib.sha256(feat.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % LOCAL_EMBEDDING_DIM
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[bucket] += sign * weight

    norm = float(math.sqrt(float(np.dot(vec, vec))))
    if norm > 0.0:
        vec = vec / norm
    return vec.tolist()


class EmbeddingService:
    def __init__(self):
        ensure_directories()
        self.cache: Dict[str, List[float]] = {}
        self.load_cache()

    def load_cache(self):
        if EMBEDDING_CACHE_PATH.exists():
            try:
                data = json.loads(EMBEDDING_CACHE_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.cache = data
            except Exception:
                self.cache = {}

    def save_cache(self):
        ensure_directories()
        EMBEDDING_CACHE_PATH.write_text(
            json.dumps(self.cache),
            encoding="utf-8",
        )

    def make_cache_key(self, text: str, provider: str, model: str) -> str:
        cleaned = " ".join(text.strip().split())
        raw = f"{provider}:{model}:{cleaned}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def embed_texts(self, texts: List[str]) -> Tuple[List[List[float]], int, int]:
        provider = get_ai_provider()
        model = get_embedding_model() if provider == "openai" else "local-hash-512"

        if provider == "openai" and not get_openai_api_key():
            raise MissingModelKeyError(
                "Missing OPENAI_API_KEY. Set OPENAI_API_KEY in .env or switch AI_PROVIDER=local."
            )

        results: List[List[float]] = [None] * len(texts)
        missing_indices: List[int] = []
        missing_texts: List[str] = []
        missing_keys: List[str] = []
        cache_hits = 0
        cache_misses = 0

        for idx, text in enumerate(texts):
            key = self.make_cache_key(text, provider, model)
            if key in self.cache:
                results[idx] = self.cache[key]
                cache_hits += 1
            else:
                missing_indices.append(idx)
                missing_texts.append(text)
                missing_keys.append(key)

        if missing_texts:
            if provider == "local":
                generated = [compute_local_embedding(t) for t in missing_texts]
            elif provider == "openai":
                generated = self.call_openai_embeddings(missing_texts, model)
            else:
                raise ValueError(f"Unsupported AI_PROVIDER '{provider}'. Use 'openai' or 'local'.")

            for idx, key, vec in zip(missing_indices, missing_keys, generated):
                normalized = normalize_vector(vec)
                self.cache[key] = normalized
                results[idx] = normalized
                cache_misses += 1

            self.save_cache()

        return results, cache_hits, cache_misses

    def embed_query(self, query: str) -> Tuple[List[float], bool]:
        vectors, hits, _ = self.embed_texts([query])
        return vectors[0], hits > 0

    def call_openai_embeddings(self, texts: List[str], model: str) -> List[List[float]]:
        api_key = get_openai_api_key()
        if not api_key:
            raise MissingModelKeyError(
                "Missing OPENAI_API_KEY. Set OPENAI_API_KEY in .env or switch AI_PROVIDER=local."
            )
        try:
            client = OpenAI(api_key=api_key, timeout=get_request_timeout())
            response = client.embeddings.create(model=model, input=texts)
            ordered = sorted(response.data, key=lambda item: item.index)
            return [item.embedding for item in ordered]
        except APITimeoutError:
            raise ModelTimeoutError("OpenAI embedding request timed out.")
        except TimeoutError:
            raise ModelTimeoutError("OpenAI embedding request timed out.")
        except Exception as exc:
            message = str(exc)
            if "timeout" in message.lower() or "timed out" in message.lower():
                raise ModelTimeoutError("OpenAI embedding request timed out.")
            if "api key" in message.lower() or "authentication" in message.lower():
                raise MissingModelKeyError("Invalid or missing OPENAI_API_KEY.")
            raise RuntimeError(f"Embedding generation failed: {message}")


embedding_service = EmbeddingService()
