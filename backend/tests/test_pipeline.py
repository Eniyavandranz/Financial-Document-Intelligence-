from pathlib import Path

from fastapi.testclient import TestClient

from app.ingestion import ingest_pdf, split_page_into_chunks
from app.llm_tools import answer_question, extract_structured_metrics
from app.vector_store import FinancialVectorStore

SAMPLE_PDF = Path(__file__).resolve().parents[2] / "sample_data" / "Apex_Financial_Q4_2025_Report.pdf"


def test_chunking_overlap():
    text = "Revenue grew strongly. " * 60
    chunks = split_page_into_chunks(text, chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 2
    assert all(len(c) <= 220 for c in chunks)


def test_chunking_terminates_when_overlap_exceeds_size():
    chunks = split_page_into_chunks("x" * 500, chunk_size=100, chunk_overlap=150)
    assert len(chunks) > 1


def test_end_to_end_rag_and_extraction():
    assert SAMPLE_PDF.exists(), "Sample financial report PDF is missing"
    doc_id, num_pages, chunks = ingest_pdf(SAMPLE_PDF, SAMPLE_PDF.name)
    assert num_pages == 3
    assert len(chunks) >= 3

    store = FinancialVectorStore()
    store.add_chunks(chunks)

    results = store.search("What was total revenue in Q4 2025?", top_k=3, doc_id=doc_id)
    assert len(results) > 0

    qa = answer_question("What was total revenue in Q4 2025?", results)
    assert "$482.5 million" in qa.answer
    assert len(qa.citations) > 0

    extraction = extract_structured_metrics(doc_id, SAMPLE_PDF.name, chunks)
    metrics = {m.name: m for m in extraction.metrics}
    assert {"Total Revenue", "Net Income", "Gross Margin"} <= set(metrics)
    assert metrics["Total Revenue"].value == "$482.5 million"
    assert metrics["Total Revenue"].page_number == 1
    assert metrics["Gross Margin"].value == "64.8%"
    assert metrics["Gross Margin"].yoy_change and "140" in metrics["Gross Margin"].yoy_change


def test_api_flow():
    from app.main import app

    with TestClient(app) as client:
        assert client.get("/health").json()["status"] == "ok"

        docs = client.get("/api/documents").json()
        assert docs, "sample document should be indexed at startup"
        doc_id = docs[0]["doc_id"]

        q = client.post("/api/query", json={"question": "What was total revenue?", "doc_id": doc_id})
        assert q.status_code == 200 and q.json()["citations"]

        ex = client.post("/api/extract", json={"doc_id": doc_id}).json()
        metric_id = ex["metrics"][0]["metric_id"]
        r = client.post(
            "/api/oversight/review",
            json={"item_id": metric_id, "doc_id": doc_id, "item_type": "metric", "status": "verified"},
        )
        assert r.status_code == 200

        ex2 = client.post("/api/extract", json={"doc_id": doc_id}).json()
        assert ex2["metrics"][0]["verification_status"] == "verified"

        assert client.post("/api/extract", json={"doc_id": "nope"}).status_code == 404
        bad = client.post("/api/documents/upload", files={"file": ("x.txt", b"hi", "text/plain")})
        assert bad.status_code == 400
