import re
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

from pypdf import PdfReader

from app.config import settings
from app.models import DocumentChunk

SECTION_PATTERNS = [
    (re.compile(r"executive summary|highlights", re.I), "Executive Summary"),
    (re.compile(r"income statement|revenue|profitability", re.I), "Income Statement"),
    (re.compile(r"balance sheet|assets|liabilities|debt", re.I), "Balance Sheet"),
    (re.compile(r"cash flow|liquidity|capital", re.I), "Cash Flow & Liquidity"),
    (re.compile(r"risk factors|outlook|guidance", re.I), "Outlook & Risk Factors"),
]


def detect_section(text: str) -> str:
    """Label a page by the first section pattern found in its opening lines."""
    header_sample = text[:200]
    for pattern, label in SECTION_PATTERNS:
        if pattern.search(header_sample):
            return label
    return "Financial Report"


def clean_text(raw: str) -> str:
    text = raw.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_page_into_chunks(
    text: str,
    chunk_size: int = settings.chunk_size,
    chunk_overlap: int = settings.chunk_overlap,
) -> List[str]:
    """Split one page into overlapping chunks, preferring sentence/line boundaries."""
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            break_pos = max(text.rfind("\n", start, end), text.rfind(". ", start, end))
            if break_pos > start + chunk_size // 2:
                end = break_pos + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        # Always move forward, even if overlap >= chunk length.
        start = max(start + 1, end - chunk_overlap)
    return chunks


def ingest_pdf(
    file_path: Path, filename: str, doc_id: Optional[str] = None
) -> Tuple[str, int, List[DocumentChunk]]:
    """Extract text page by page and build overlapping, page-cited chunks."""
    reader = PdfReader(str(file_path))
    doc_id = doc_id or f"doc_{uuid.uuid4().hex[:8]}"
    all_chunks: List[DocumentChunk] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        cleaned = clean_text(page.extract_text() or "")
        if not cleaned:
            continue
        section = detect_section(cleaned)
        for sub_idx, chunk_text in enumerate(split_page_into_chunks(cleaned), start=1):
            all_chunks.append(
                DocumentChunk(
                    chunk_id=f"{doc_id}_p{page_idx}_c{sub_idx}",
                    doc_id=doc_id,
                    doc_name=filename,
                    page_number=page_idx,
                    section=section,
                    text=chunk_text,
                )
            )

    return doc_id, len(reader.pages), all_chunks
