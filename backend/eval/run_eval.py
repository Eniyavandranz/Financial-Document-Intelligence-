import json
from pathlib import Path
from typing import List

from app.ingestion import ingest_pdf
from app.llm_tools import answer_question, extract_structured_metrics
from app.models import EvalSummary
from app.vector_store import FinancialVectorStore

PDF_NAME = "Apex_Financial_Q4_2025_Report.pdf"


def _find_file(candidates: List[str]) -> Path:
    for candidate in candidates:
        p = Path(candidate)
        if p.exists():
            return p
    raise FileNotFoundError(f"None of {candidates} exist.")


def run_benchmark_suite() -> EvalSummary:
    """Run retrieval, groundedness and structured-extraction benchmarks."""
    dataset_path = _find_file(["eval/benchmark_dataset.json", "backend/eval/benchmark_dataset.json"])
    pdf_path = _find_file(
        [
            f"sample_data/{PDF_NAME}",
            f"../sample_data/{PDF_NAME}",
            f"sample_data/{PDF_NAME}".replace("sample_data", "../sample_data"),
        ]
    )

    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    doc_id, _, chunks = ingest_pdf(pdf_path, pdf_path.name, doc_id="eval_doc")

    store = FinancialVectorStore()
    store.add_chunks(chunks)

    extraction = extract_structured_metrics(doc_id, pdf_path.name, chunks)
    extracted_lookup = {m.name.lower(): m.value.lower() for m in extraction.metrics}

    recall_hits = grounded_hits = metric_hits = 0
    latencies: List[float] = []
    details: List[dict] = []

    for case in cases:
        retrieved = store.search(case["question"], top_k=3, doc_id=doc_id)
        retrieved_pages = {c.page_number for c, _ in retrieved}
        recall_ok = case["expected_page"] in retrieved_pages
        recall_hits += recall_ok

        qa_resp = answer_question(case["question"], retrieved)
        latencies.append(qa_resp.latency_ms)

        expected_val = case["expected_value"].lower()
        answer_lower = qa_resp.answer.lower()
        grounded_ok = expected_val in answer_lower and f"page {case['expected_page']}" in answer_lower
        grounded_hits += grounded_ok

        extracted_val = extracted_lookup.get(case["metric_name"].lower(), "")
        metric_ok = bool(extracted_val) and (expected_val in extracted_val or extracted_val in expected_val)
        metric_hits += metric_ok

        details.append(
            {
                "id": case["id"],
                "question": case["question"],
                "expected_value": case["expected_value"],
                "expected_page": case["expected_page"],
                "retrieved_pages": sorted(retrieved_pages),
                "recall_pass": recall_ok,
                "grounded_pass": grounded_ok,
                "extraction_pass": metric_ok,
                "latency_ms": qa_resp.latency_ms,
            }
        )

    total = max(1, len(cases))
    return EvalSummary(
        total_cases=len(cases),
        retrieval_recall_at_k=round(recall_hits / total, 3),
        citation_groundedness=round(grounded_hits / total, 3),
        metric_extraction_accuracy=round(metric_hits / total, 3),
        avg_latency_ms=round(sum(latencies) / total, 2),
        details=details,
    )


if __name__ == "__main__":
    print(json.dumps(run_benchmark_suite().model_dump(), indent=2))
