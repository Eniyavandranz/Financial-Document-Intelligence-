from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class DocumentChunk(BaseModel):
    chunk_id: str
    doc_id: str
    doc_name: str
    page_number: int
    section: str = "General"
    text: str


class DocumentMetadata(BaseModel):
    doc_id: str
    filename: str
    num_pages: int
    num_chunks: int
    uploaded_at: datetime


class Citation(BaseModel):
    chunk_id: str
    doc_id: str
    doc_name: str
    page_number: int
    score: float
    excerpt: str


class QueryRequest(BaseModel):
    question: str = Field(..., min_length=3, description="Financial question to answer")
    doc_id: Optional[str] = Field(None, description="Optional document ID filter")
    top_k: int = Field(4, ge=1, le=10)


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    confidence: float
    mode: Literal["llm", "local_fallback"]
    latency_ms: float


class ExtractedMetric(BaseModel):
    metric_id: str
    name: str
    value: str
    period: str
    unit: str = "USD"
    yoy_change: Optional[str] = None
    page_number: int
    source_excerpt: str
    confidence: float = Field(ge=0.0, le=1.0)
    verification_status: Literal["pending", "verified", "flagged"] = "pending"


class ExtractionRequest(BaseModel):
    doc_id: str


class ExtractionResponse(BaseModel):
    doc_id: str
    doc_name: str
    company_name: str
    reporting_period: str
    metrics: List[ExtractedMetric]
    mode: Literal["llm_tool_calling", "local_fallback"]
    latency_ms: float


class OversightReviewRequest(BaseModel):
    item_id: str
    doc_id: str
    item_type: Literal["metric", "qa_answer"]
    status: Literal["verified", "flagged"]
    reviewer: str = "Analyst"
    notes: Optional[str] = None


class OversightRecord(OversightReviewRequest):
    timestamp: datetime


class EvalSummary(BaseModel):
    total_cases: int
    retrieval_recall_at_k: float
    citation_groundedness: float
    metric_extraction_accuracy: float
    avg_latency_ms: float
    details: List[dict]
