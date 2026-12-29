import re
from typing import List
from backend.config import get_chunk_overlap_words, get_chunk_size_words

STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "for", "from", "how", "i", "if", "in", "is", "it", "me", "my", "of",
    "on", "or", "our", "should", "that", "the", "their", "them", "they",
    "this", "to", "us", "was", "we", "what", "when", "where", "which",
    "who", "why", "will", "with", "you", "your",
}


def split_long_paragraph(paragraph: str, max_words: int, overlap_words: int) -> List[str]:
    words = paragraph.split()
    if len(words) <= max_words:
        return [paragraph.strip()]

    chunks = []
    step = max(1, max_words - overlap_words)
    start = 0
    while start < len(words):
        end = start + max_words
        part = " ".join(words[start:end]).strip()
        if part:
            chunks.append(part)
        if end >= len(words):
            break
        start += step
    return chunks


def chunk_text(text: str, max_words: int = None, overlap_words: int = None) -> List[str]:
    if max_words is None:
        max_words = get_chunk_size_words()
    if overlap_words is None:
        overlap_words = get_chunk_overlap_words()

    normalized = text.replace("\r\n", "\n").strip()
    if not normalized:
        return []

    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
    chunks = []
    current_parts = []
    current_words = 0

    for paragraph in raw_paragraphs:
        para_words = len(paragraph.split())

        if para_words > max_words:
            if current_parts:
                chunks.append("\n\n".join(current_parts))
                current_parts = []
                current_words = 0
            chunks.extend(split_long_paragraph(paragraph, max_words, overlap_words))
            continue

        if current_words > 0 and current_words + para_words > max_words:
            chunks.append("\n\n".join(current_parts))
            current_parts = [paragraph]
            current_words = para_words
        else:
            current_parts.append(paragraph)
            current_words += para_words

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks


def extract_highlight_terms(query: str, text: str) -> List[str]:
    query_tokens = re.findall(r"[a-zA-Z0-9_-]{3,}", query.lower())
    text_lower = text.lower()
    matched = []
    for token in query_tokens:
        if token in STOP_WORDS:
            continue
        if token in text_lower and token not in matched:
            matched.append(token)
    return matched[:8]
