import shutil
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.ingestion import ingest_pdf
from app.llm_tools import answer_question, extract_structured_metrics
from app.models import (
    DocumentMetadata,
    EvalSummary,
    ExtractionRequest,
    ExtractionResponse,
    OversightRecord,
    OversightReviewRequest,
    QueryRequest,
    QueryResponse,
)
from app.oversight import OversightAuditStore
from app.vector_store import FinancialVectorStore
from eval.run_eval import run_benchmark_suite

vector_store = FinancialVectorStore()
audit_store = OversightAuditStore()
documents_registry: Dict[str, DocumentMetadata] = {}
extractions_cache: Dict[str, ExtractionResponse] = {}

SAMPLE_PDF_NAME = "Apex_Financial_Q4_2025_Report.pdf"


def _bootstrap_sample_document() -> None:
    """Index the bundled sample financial report if it can be found."""
    candidates = [
        Path("sample_data") / SAMPLE_PDF_NAME,
        Path("../sample_data") / SAMPLE_PDF_NAME,
    ]
    for path in candidates:
        if path.exists():
            doc_id, num_pages, chunks = ingest_pdf(path, path.name, doc_id="doc_sample_apex_q4")
            vector_store.add_chunks(chunks)
            documents_registry[doc_id] = DocumentMetadata(
                doc_id=doc_id,
                filename=path.name,
                num_pages=num_pages,
                num_chunks=len(chunks),
                uploaded_at=datetime.now(timezone.utc),
            )
            break


@asynccontextmanager
async def lifespan(_: FastAPI):
    _bootstrap_sample_document()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="RAG, structured extraction, tool calling, and human oversight for financial filings",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict:
    return {
        "status": "ok",
        "llm_mode": "openai" if settings.has_llm_key else "local_fallback",
        "indexed_documents": len(documents_registry),
        "indexed_chunks": len(vector_store.chunks),
    }


@app.get("/api/documents", response_model=List[DocumentMetadata])
def list_documents() -> List[DocumentMetadata]:
    return list(documents_registry.values())


@app.post("/api/documents/upload", response_model=DocumentMetadata)
async def upload_document(file: UploadFile = File(...)) -> DocumentMetadata:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF financial filings are supported.")

    safe_name = Path(file.filename).name  # strip any path components
    save_path = settings.data_dir / "uploads" / safe_name
    with save_path.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        doc_id, num_pages, chunks = ingest_pdf(save_path, safe_name)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not read this PDF: {exc}") from exc
    if not chunks:
        raise HTTPException(status_code=422, detail="Could not extract readable text from this PDF.")

    vector_store.add_chunks(chunks)
    meta = DocumentMetadata(
        doc_id=doc_id,
        filename=safe_name,
        num_pages=num_pages,
        num_chunks=len(chunks),
        uploaded_at=datetime.now(timezone.utc),
    )
    documents_registry[doc_id] = meta
    return meta


@app.post("/api/query", response_model=QueryResponse)
def query_documents(request: QueryRequest) -> QueryResponse:
    if request.doc_id and request.doc_id not in documents_registry:
        raise HTTPException(status_code=404, detail=f"Document '{request.doc_id}' not found.")
    retrieved = vector_store.search(
        query=request.question,
        top_k=request.top_k,
        doc_id=request.doc_id,
    )
    return answer_question(request.question, retrieved)


@app.post("/api/extract", response_model=ExtractionResponse)
def extract_metrics(request: ExtractionRequest) -> ExtractionResponse:
    meta = documents_registry.get(request.doc_id)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Document '{request.doc_id}' not found.")

    if request.doc_id in extractions_cache:
        response = extractions_cache[request.doc_id]
    else:
        chunks = vector_store.get_doc_chunks(request.doc_id)
        response = extract_structured_metrics(request.doc_id, meta.filename, chunks)
        extractions_cache[request.doc_id] = response

    # Apply any saved human review decisions.
    for metric in response.metrics:
        if metric.metric_id in audit_store.latest_status:
            metric.verification_status = audit_store.latest_status[metric.metric_id].status

    return response


@app.post("/api/oversight/review", response_model=OversightRecord)
def submit_oversight_review(request: OversightReviewRequest) -> OversightRecord:
    record = audit_store.record_review(request)
    cached = extractions_cache.get(request.doc_id)
    if cached:
        for metric in cached.metrics:
            if metric.metric_id == request.item_id:
                metric.verification_status = request.status
    return record


@app.get("/api/oversight/audit-log", response_model=List[OversightRecord])
def get_audit_log() -> List[OversightRecord]:
    return audit_store.list_records()


@app.get("/api/eval/run", response_model=EvalSummary)
def run_evaluation() -> EvalSummary:
    return run_benchmark_suite()
