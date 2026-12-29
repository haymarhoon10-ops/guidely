from typing import List, Optional
from pydantic import BaseModel, Field


class ChunkRecord(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    category: str = "General"
    tags: List[str] = Field(default_factory=list)
    chunk_index: int
    text: str
    content_hash: str


class DocumentRecord(BaseModel):
    doc_id: str
    filename: str
    category: str = "General"
    tags: List[str] = Field(default_factory=list)
    content_hash: str
    chunk_count: int = 0
    char_count: int = 0
    updated_at: str
    source_type: str = "sample"


class DocumentCreateRequest(BaseModel):
    filename: str
    content: str
    category: str = "General"
    tags: List[str] = Field(default_factory=list)


class DocumentUpdateRequest(BaseModel):
    content: str
    category: Optional[str] = None
    tags: Optional[List[str]] = None


class ChatTurn(BaseModel):
    question: str
    answer: str


class AskRequest(BaseModel):
    question: str
    top_k: int = 3
    category: Optional[str] = None
    history: List[ChatTurn] = Field(default_factory=list)


class SourceReference(BaseModel):
    doc_id: str
    filename: str
    category: str
    chunk_id: str
    chunk_index: int
    score: float
    snippet: str
    highlighted_terms: List[str] = Field(default_factory=list)


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: List[SourceReference]
    latency_ms: float
    cache_hit: bool
    provider: str


class EmbeddingItem(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    category: str = "General"
    tags: List[str] = Field(default_factory=list)
    chunk_index: int
    text: str
    content_hash: str
    embedding: List[float]


class EmbeddingPersistRequest(BaseModel):
    items: Optional[List[EmbeddingItem]] = None


class EmbeddingSearchRequest(BaseModel):
    query: str
    top_k: int = 3
    category: Optional[str] = None


class LoginRequest(BaseModel):
    role: str = "reader"
    password: str = ""
