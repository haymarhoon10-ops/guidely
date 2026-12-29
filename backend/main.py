from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.config import ensure_directories, get_ai_provider, get_openai_api_key
from backend.models.record import LoginRequest
from backend.routes import documents, embeddings, search
from backend.services.auth import verify_login
from backend.services.doc_manager import reindex_all
from backend.services.embedder import MissingModelKeyError
from backend.services.metrics import metrics_service
from backend.services.vector_store import vector_store


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_directories()
    if len(vector_store.chunks) == 0:
        try:
            reindex_all(force=False)
        except MissingModelKeyError:
            pass
    yield


app = FastAPI(
    title="Guidely Knowledge Assistant API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents.router)
app.include_router(embeddings.router)
app.include_router(search.router)


@app.get("/")
def root():
    return {
        "name": "Guidely Knowledge Assistant API",
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
    }


@app.get("/health")
def health_check():
    provider = get_ai_provider()
    return {
        "status": "ok",
        "provider": provider,
        "openai_key_configured": bool(get_openai_api_key()),
        "documents_count": len(vector_store.documents),
        "chunks_count": len(vector_store.chunks),
        "vector_dimension": vector_store.dimension or 0,
    }


@app.get("/metrics")
def get_metrics():
    return metrics_service.get_summary(
        doc_count=len(vector_store.documents),
        chunk_count=len(vector_store.chunks),
    )


@app.post("/api/auth/login")
def login(payload: LoginRequest):
    return verify_login(payload.role, payload.password)
