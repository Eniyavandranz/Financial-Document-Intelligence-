# Financial Document Intelligence & Knowledge Assistant

A full-stack application for analyzing financial filings. Upload a PDF and you can ask questions answered with page-level citations, extract structured KPIs, review each extracted figure as a human analyst, and run an automated evaluation benchmark.

It works with no API key: when `OPENAI_API_KEY` is empty, the app uses a deterministic offline fallback (TF-IDF retrieval and regex extraction). With a key, it uses OpenAI embeddings and tool calling.

## Architecture

```text
+-----------------------+       REST API        +----------------------------------------+
|   React Frontend      | <-------------------> |           FastAPI Backend              |
|  - PDF Upload         |                       |  - Ingestion & Page-Aware Chunking     |
|  - Cited QA Chat      |                       |  - FAISS Vector Store & Retrieval      |
|  - Metrics Table      |                       |  - LLM Tool Calling (Structured JSON)  |
|  - Human Verification |                       |  - Human Oversight & Audit Logger      |
|  - Eval Dashboard     |                       |  - Automated Eval Benchmark Runner     |
+-----------------------+                       +----------------------------------------+
                                                                  |
                                                                  v
                                                +----------------------------------------+
                                                |  OpenAI / Compatible LLM API           |
                                                |  (with offline deterministic fallback) |
                                                +----------------------------------------+
```

## Tech Stack

- **Backend**: Python 3.11, FastAPI, Pydantic, pypdf, FAISS, NumPy, scikit-learn, OpenAI SDK
- **Frontend**: React 18, Vite, Lucide Icons
- **DevOps**: Docker, Docker Compose, Nginx, Pytest

## Quick Start

### Option 1: Docker Compose (recommended)

```bash
cp .env.example .env
# Optional: add OPENAI_API_KEY in .env (runs in local fallback mode if omitted)
docker compose up --build
```

- Frontend UI: http://localhost:3000
- Backend API docs (Swagger): http://localhost:8000/docs

### Option 2: Local development

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example .env     # optional
uvicorn app.main:app --reload --port 8000
```

Run the backend from the `backend/` directory. The sample PDF is found at `../sample_data/`.

Frontend:

```bash
cd frontend
npm install
npm run dev
```

The dev server runs at http://localhost:3000.

## Tests and Evaluation

```bash
cd backend
pytest -v                    # unit and pipeline tests
python -m eval.run_eval      # retrieval / groundedness / extraction benchmark
```

## Sample Data

`sample_data/Apex_Financial_Q4_2025_Report.pdf` is a fictional three-page quarterly report. It is indexed automatically at startup, so you can try Q&A with citations and metric extraction immediately. `sample_data/generate_sample_pdf.py` regenerates it (requires `reportlab`).

## API Overview

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Status and LLM mode |
| GET | `/api/documents` | List indexed documents |
| POST | `/api/documents/upload` | Upload and index a PDF |
| POST | `/api/query` | Cited question answering |
| POST | `/api/extract` | Structured KPI extraction |
| POST | `/api/oversight/review` | Verify or flag an extracted item |
| GET | `/api/oversight/audit-log` | Audit trail of reviews |
| GET | `/api/eval/run` | Run the evaluation benchmark |

## Project Structure

```text
Financial-Document-Intelligence/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py            # FastAPI routes
│   │   ├── config.py          # Environment & model configuration
│   │   ├── models.py          # Pydantic schemas
│   │   ├── ingestion.py       # PDF parser & overlapping page-aware chunker
│   │   ├── vector_store.py    # FAISS vector index & similarity search
│   │   ├── llm_tools.py       # RAG synthesis & tool-calling metric extractor
│   │   └── oversight.py       # Human verification & audit logging
│   ├── eval/
│   │   ├── benchmark_dataset.json
│   │   └── run_eval.py
│   └── tests/
│       └── test_pipeline.py
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       └── components/
└── sample_data/
    └── Apex_Financial_Q4_2025_Report.pdf
```

## License

MIT License
