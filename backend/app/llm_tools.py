import json
import re
import time
import uuid
from typing import List, Optional, Tuple

from app.config import settings
from app.models import (
    Citation,
    DocumentChunk,
    ExtractedMetric,
    ExtractionResponse,
    QueryResponse,
)

# Tool schema used for LLM function / tool calling during structured extraction.
EXTRACT_METRICS_TOOL = {
    "type": "function",
    "function": {
        "name": "record_financial_metrics",
        "description": "Extract structured financial KPIs with exact page numbers and verbatim source quotes.",
        "parameters": {
            "type": "object",
            "properties": {
                "company_name": {"type": "string"},
                "reporting_period": {"type": "string"},
                "metrics": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "value": {"type": "string"},
                            "period": {"type": "string"},
                            "unit": {"type": "string"},
                            "yoy_change": {"type": "string"},
                            "page_number": {"type": "integer"},
                            "source_excerpt": {"type": "string"},
                            "confidence": {"type": "number"},
                        },
                        "required": ["name", "value", "period", "page_number", "source_excerpt", "confidence"],
                    },
                },
            },
            "required": ["company_name", "reporting_period", "metrics"],
        },
    },
}


def build_citations(retrieved: List[Tuple[DocumentChunk, float]]) -> List[Citation]:
    citations: List[Citation] = []
    for chunk, score in retrieved:
        excerpt = chunk.text[:280].strip()
        if len(chunk.text) > 280:
            excerpt += "..."
        citations.append(
            Citation(
                chunk_id=chunk.chunk_id,
                doc_id=chunk.doc_id,
                doc_name=chunk.doc_name,
                page_number=chunk.page_number,
                score=round(score, 3),
                excerpt=excerpt,
            )
        )
    return citations


def _elapsed_ms(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 2)


def answer_question(
    question: str,
    retrieved: List[Tuple[DocumentChunk, float]],
) -> QueryResponse:
    start = time.perf_counter()
    citations = build_citations(retrieved)

    if not retrieved:
        return QueryResponse(
            answer="No indexed financial documents match your query. Please upload a PDF filing first.",
            citations=[],
            confidence=0.0,
            mode="local_fallback",
            latency_ms=_elapsed_ms(start),
        )

    context_blocks = [
        f"[Source: {c.doc_name}, Page {c.page_number}, Section: {c.section}]\n{c.text}"
        for c, _ in retrieved
    ]
    context_str = "\n\n---\n\n".join(context_blocks)

    if settings.has_llm_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key)
            completion = client.chat.completions.create(
                model=settings.openai_model,
                temperature=0.1,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a financial analyst assistant. Answer strictly using the provided "
                            "filing excerpts. Cite page numbers inline like [Page 2]. If the answer is "
                            "not present in the excerpts, state that explicitly."
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Context:\n{context_str}\n\nQuestion: {question}",
                    },
                ],
            )
            answer_text = completion.choices[0].message.content or ""
            avg_score = sum(s for _, s in retrieved) / len(retrieved)
            return QueryResponse(
                answer=answer_text,
                citations=citations,
                confidence=round(min(0.99, max(0.5, avg_score)), 2),
                mode="llm",
                latency_ms=_elapsed_ms(start),
            )
        except Exception:
            pass  # fall through to the offline synthesizer

    # Deterministic grounded fallback (runs offline, no API key needed).
    q_terms = {w.lower().strip(".,?%") for w in question.split() if len(w) > 2}
    scored_sentences: List[Tuple[int, int, str]] = []
    for chunk, _ in retrieved:
        for sent in re.split(r"(?<=[.!?])\s+|\n+", chunk.text):
            s_clean = sent.strip()
            if len(s_clean) < 18:
                continue
            hits = sum(1 for term in q_terms if term in s_clean.lower())
            if hits > 0:
                scored_sentences.append((hits, chunk.page_number, s_clean))

    # sorted() is stable, so ties keep retrieval order (best chunk first).
    scored_sentences.sort(key=lambda x: x[0], reverse=True)
    if scored_sentences:
        top_lines = scored_sentences[:3]
        answer_text = " ".join(f"{text} [Page {page}]" for _, page, text in top_lines)
        confidence = min(0.95, round(0.55 + 0.1 * top_lines[0][0], 2))
    else:
        best_chunk = retrieved[0][0]
        answer_text = (
            f"Based on {best_chunk.doc_name} [Page {best_chunk.page_number}], "
            f"the most relevant disclosure states: {best_chunk.text[:320]}..."
        )
        confidence = round(max(0.4, retrieved[0][1]), 2)

    return QueryResponse(
        answer=answer_text,
        citations=citations,
        confidence=confidence,
        mode="local_fallback",
        latency_ms=_elapsed_ms(start),
    )


_AMOUNT = r"(\$[\d,]+(?:\.\d+)?\s*(?:million|billion|M|B)?)"

METRIC_REGEX_RULES = [
    ("Total Revenue", re.compile(r"(?:Total\s+)?Revenue\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    ("Net Income", re.compile(r"Net\s+Income\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    ("Adjusted EBITDA", re.compile(r"(?:Adjusted\s+)?EBITDA\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    ("Gross Margin", re.compile(r"Gross\s+Margin\s*[:\-]?\s*(\d+(?:\.\d+)?%)", re.I), "%"),
    ("Diluted EPS", re.compile(r"(?:Diluted\s+)?EPS\s*[:\-]?\s*(\$\d+(?:\.\d+)?)", re.I), "USD/share"),
    ("Operating Cash Flow", re.compile(r"Operating\s+Cash\s+Flow\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    ("Free Cash Flow", re.compile(r"Free\s+Cash\s+Flow\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    ("Total Debt", re.compile(r"Total\s+Debt\s*[:\-]?\s*" + _AMOUNT, re.I), "USD"),
    (
        "Cash and Cash Equivalents",
        re.compile(r"Cash\s+and\s+Cash\s+Equivalents\s*[:\-]?\s*" + _AMOUNT, re.I),
        "USD",
    ),
]


def _extract_yoy_near(text: str, match_end: int) -> Optional[str]:
    window = text[match_end : match_end + 80]
    m = re.search(r"([+-]?\d+(?:\.\d+)?\s*(?:%|bps)\s*(?:YoY|year-over-year)?)", window, re.I)
    return m.group(1).strip() if m else None


def extract_structured_metrics(
    doc_id: str, doc_name: str, chunks: List[DocumentChunk]
) -> ExtractionResponse:
    start = time.perf_counter()
    combined = "\n\n".join(f"[Page {c.page_number}]\n{c.text}" for c in chunks)

    if settings.has_llm_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=settings.openai_api_key)
            resp = client.chat.completions.create(
                model=settings.openai_model,
                temperature=0.0,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Extract key financial KPIs from the document using the record_financial_metrics "
                            "tool. Include exact page numbers and short verbatim source excerpts."
                        ),
                    },
                    {"role": "user", "content": combined[:14000]},
                ],
                tools=[EXTRACT_METRICS_TOOL],
                tool_choice={"type": "function", "function": {"name": "record_financial_metrics"}},
            )
            tool_call = resp.choices[0].message.tool_calls[0]
            payload = json.loads(tool_call.function.arguments)
            metrics = [
                ExtractedMetric(
                    metric_id=f"m_{uuid.uuid4().hex[:8]}",
                    name=item["name"],
                    value=item["value"],
                    period=item.get("period", "Reporting Period"),
                    unit=item.get("unit", "USD"),
                    yoy_change=item.get("yoy_change"),
                    page_number=int(item["page_number"]),
                    source_excerpt=item["source_excerpt"],
                    confidence=max(0.0, min(1.0, float(item.get("confidence", 0.9)))),
                )
                for item in payload.get("metrics", [])
            ]
            return ExtractionResponse(
                doc_id=doc_id,
                doc_name=doc_name,
                company_name=payload.get("company_name", "Unknown Issuer"),
                reporting_period=payload.get("reporting_period", "Unspecified Period"),
                metrics=metrics,
                mode="llm_tool_calling",
                latency_ms=_elapsed_ms(start),
            )
        except Exception:
            pass  # fall through to deterministic extraction

    # Deterministic regex extraction fallback.
    company_match = re.search(
        r"([A-Z][A-Za-z0-9&]+(?:[ ][A-Z][A-Za-z0-9&]+)*[ ](?:Corp\.|Corporation|Inc\.|Holdings Corp\.|Holdings|Group|Financial|Capital))",
        combined,
    )
    period_match = re.search(r"(Q[1-4]\s+20\d{2}|FY\s*20\d{2}|Fourth Quarter 20\d{2})", combined, re.I)
    company_name = company_match.group(1).strip() if company_match else doc_name.replace(".pdf", "")
    reporting_period = period_match.group(1).strip() if period_match else "Latest Reporting Period"

    seen = set()
    extracted: List[ExtractedMetric] = []
    for chunk in chunks:
        for metric_name, pattern, unit in METRIC_REGEX_RULES:
            if metric_name in seen:
                continue
            match = pattern.search(chunk.text)
            if not match:
                continue
            seen.add(metric_name)
            snippet_start = max(0, match.start() - 40)
            snippet_end = min(len(chunk.text), match.end() + 90)
            excerpt = chunk.text[snippet_start:snippet_end].replace("\n", " ").strip()
            extracted.append(
                ExtractedMetric(
                    metric_id=f"m_{uuid.uuid4().hex[:8]}",
                    name=metric_name,
                    value=match.group(1).strip(),
                    period=reporting_period,
                    unit=unit,
                    yoy_change=_extract_yoy_near(chunk.text, match.end()),
                    page_number=chunk.page_number,
                    source_excerpt=excerpt,
                    confidence=0.92,
                )
            )

    return ExtractionResponse(
        doc_id=doc_id,
        doc_name=doc_name,
        company_name=company_name,
        reporting_period=reporting_period,
        metrics=extracted,
        mode="local_fallback",
        latency_ms=_elapsed_ms(start),
    )
