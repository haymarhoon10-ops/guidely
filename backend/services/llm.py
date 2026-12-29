import re
from typing import Dict, List, Tuple
from openai import APITimeoutError, OpenAI
from backend.config import (
    get_ai_provider,
    get_chat_model,
    get_openai_api_key,
    get_request_timeout,
)
from backend.services.chunker import STOP_WORDS
from backend.services.embedder import MissingModelKeyError, ModelTimeoutError, simple_stem


def build_context_text(retrieved: List[Tuple[Dict, float]]) -> str:
    blocks = []
    for index, (chunk, score) in enumerate(retrieved, start=1):
        filename = chunk["filename"]
        chunk_idx = chunk["chunk_index"]
        text = chunk["text"].strip()
        blocks.append(f"[Source {index}: {filename} | chunk {chunk_idx} | score {score:.2f}]\n{text}")
    return "\n\n".join(blocks)


def generate_local_answer(question: str, retrieved: List[Tuple[Dict, float]]) -> str:
    q_tokens = {
        simple_stem(t)
        for t in re.findall(r"[a-zA-Z0-9]+", question.lower())
        if len(t) > 1 and t not in STOP_WORDS
    }

    scored_sentences = []
    for rank, (chunk, chunk_score) in enumerate(retrieved):
        filename = chunk["filename"]
        clean_text = re.sub(r"\s+", " ", chunk["text"]).strip()
        raw_sentences = re.split(r"(?<=[.!?])\s+", clean_text)

        for sentence in raw_sentences:
            s_clean = sentence.strip()
            if len(s_clean) < 18:
                continue
            s_tokens = {
                simple_stem(t)
                for t in re.findall(r"[a-zA-Z0-9]+", s_clean.lower())
                if len(t) > 1 and t not in STOP_WORDS
            }
            overlap = len(q_tokens.intersection(s_tokens))
            rank_bonus = max(0.0, 0.35 - (rank * 0.12))
            total_score = (overlap * 1.4) + (chunk_score * 2.0) + rank_bonus
            scored_sentences.append((total_score, s_clean, filename))

    if not scored_sentences:
        top_chunk = retrieved[0][0]
        snippet = top_chunk["text"].strip()[:280]
        return f"According to [{top_chunk['filename']}], {snippet}"

    scored_sentences.sort(key=lambda item: item[0], reverse=True)
    chosen = []
    used_texts = set()
    cited_files = []

    for _, sentence, filename in scored_sentences:
        if sentence in used_texts:
            continue
        used_texts.add(sentence)
        chosen.append(sentence)
        if filename not in cited_files:
            cited_files.append(filename)
        if len(chosen) >= 3:
            break

    citations = ", ".join(f"[{name}]" for name in cited_files)
    summary = " ".join(chosen)
    return f"{summary} (Sources: {citations})"


def generate_openai_answer(
    question: str,
    retrieved: List[Tuple[Dict, float]],
    history: List[Dict],
) -> str:
    api_key = get_openai_api_key()
    if not api_key:
        raise MissingModelKeyError(
            "Missing OPENAI_API_KEY. Set OPENAI_API_KEY in .env or switch AI_PROVIDER=local."
        )

    context_text = build_context_text(retrieved)
    messages = [
        {
            "role": "system",
            "content": (
                "You are Guidely, an internal company knowledge assistant. "
                "Answer the user's question concisely in plain language using only the provided sources. "
                "Always cite the relevant source filenames in brackets, for example [policy.txt]. "
                "If the sources do not fully answer the question, state what is covered clearly."
            ),
        }
    ]

    for turn in history[-4:]:
        q_prev = turn.get("question", "").strip()
        a_prev = turn.get("answer", "").strip()
        if q_prev and a_prev:
            messages.append({"role": "user", "content": q_prev})
            messages.append({"role": "assistant", "content": a_prev})

    messages.append(
        {
            "role": "user",
            "content": f"Context:\n{context_text}\n\nQuestion: {question}",
        }
    )

    try:
        client = OpenAI(api_key=api_key, timeout=get_request_timeout())
        response = client.chat.completions.create(
            model=get_chat_model(),
            messages=messages,
            temperature=0.2,
            max_tokens=350,
        )
        content = response.choices[0].message.content
        return (content or "").strip()
    except APITimeoutError:
        raise ModelTimeoutError("OpenAI answer generation timed out.")
    except TimeoutError:
        raise ModelTimeoutError("OpenAI answer generation timed out.")
    except Exception as exc:
        message = str(exc)
        if "timeout" in message.lower() or "timed out" in message.lower():
            raise ModelTimeoutError("OpenAI answer generation timed out.")
        if "api key" in message.lower() or "authentication" in message.lower():
            raise MissingModelKeyError("Invalid or missing OPENAI_API_KEY.")
        raise RuntimeError(f"Answer generation failed: {message}")


def generate_answer(
    question: str,
    retrieved: List[Tuple[Dict, float]],
    history: List[Dict] = None,
) -> str:
    if history is None:
        history = []

    provider = get_ai_provider()
    if provider == "local":
        return generate_local_answer(question, retrieved)
    if provider == "openai":
        return generate_openai_answer(question, retrieved, history)
    raise ValueError(f"Unsupported AI_PROVIDER '{provider}'. Use 'openai' or 'local'.")
