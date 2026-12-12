from typing import List, Optional, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    import faiss  # type: ignore

    FAISS_AVAILABLE = True
except ImportError:  # pragma: no cover
    FAISS_AVAILABLE = False

from app.config import settings
from app.models import DocumentChunk


class FinancialVectorStore:
    """Vector index: OpenAI dense embeddings + FAISS, with a local TF-IDF fallback."""

    def __init__(self) -> None:
        self.chunks: List[DocumentChunk] = []
        self._embeddings: Optional[np.ndarray] = None
        self._faiss_index = None
        self._vectorizer: Optional[TfidfVectorizer] = None
        self._use_openai = settings.has_llm_key

    def _embed_with_openai(self, texts: List[str]) -> np.ndarray:
        from openai import OpenAI

        client = OpenAI(api_key=settings.openai_api_key)
        response = client.embeddings.create(
            model=settings.openai_embedding_model,
            input=texts,
        )
        vectors = np.array([item.embedding for item in response.data], dtype="float32")
        norms = np.linalg.norm(vectors, axis=1, keepdims=True) + 1e-10
        return vectors / norms

    def _fit_tfidf(self, corpus: List[str]) -> np.ndarray:
        self._vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            max_features=2048,
        )
        sparse = self._vectorizer.fit_transform(corpus)
        dense = sparse.toarray().astype("float32")
        norms = np.linalg.norm(dense, axis=1, keepdims=True) + 1e-10
        return dense / norms

    def _rebuild_index(self) -> None:
        if not self.chunks:
            self._embeddings = None
            self._faiss_index = None
            return

        corpus = [c.text for c in self.chunks]
        if self._use_openai:
            try:
                matrix = self._embed_with_openai(corpus)
            except Exception:
                self._use_openai = False
                matrix = self._fit_tfidf(corpus)
        else:
            matrix = self._fit_tfidf(corpus)

        self._embeddings = np.ascontiguousarray(matrix.astype("float32"))
        if FAISS_AVAILABLE:
            index = faiss.IndexFlatIP(self._embeddings.shape[1])
            index.add(self._embeddings)
            self._faiss_index = index

    def _embed_query(self, query: str) -> np.ndarray:
        if self._use_openai:
            try:
                return self._embed_with_openai([query]).astype("float32")
            except Exception:
                # Index and query must share one embedding space; rebuild locally.
                self._use_openai = False
                self._rebuild_index()
        assert self._vectorizer is not None
        dense = self._vectorizer.transform([query]).toarray().astype("float32")
        norm = np.linalg.norm(dense, axis=1, keepdims=True) + 1e-10
        return (dense / norm).astype("float32")

    def add_chunks(self, new_chunks: List[DocumentChunk]) -> int:
        self.chunks.extend(new_chunks)
        self._rebuild_index()
        return len(new_chunks)

    def get_doc_chunks(self, doc_id: str) -> List[DocumentChunk]:
        return [c for c in self.chunks if c.doc_id == doc_id]

    def search(
        self,
        query: str,
        top_k: int = 4,
        doc_id: Optional[str] = None,
    ) -> List[Tuple[DocumentChunk, float]]:
        if not self.chunks or self._embeddings is None:
            return []

        query_vec = np.ascontiguousarray(self._embed_query(query))

        # Score every chunk when filtering by document so the filter can't starve results.
        search_k = len(self.chunks) if doc_id else min(len(self.chunks), max(top_k * 3, 12))
        if FAISS_AVAILABLE and self._faiss_index is not None:
            scores, indices = self._faiss_index.search(query_vec, search_k)
            candidates = [
                (self.chunks[int(idx)], float(score))
                for idx, score in zip(indices[0], scores[0])
                if idx >= 0
            ]
        else:
            sims = (self._embeddings @ query_vec.T).squeeze(-1)
            order = np.argsort(-sims)[:search_k]
            candidates = [(self.chunks[int(i)], float(sims[int(i)])) for i in order]

        if doc_id:
            candidates = [(c, s) for c, s in candidates if c.doc_id == doc_id]

        # Small lexical boost so exact figure/KPI terms win ties.
        q_tokens = {tok.lower().strip(".,?%") for tok in query.split() if len(tok) > 2}
        reranked: List[Tuple[DocumentChunk, float]] = []
        for chunk, base_score in candidates:
            lower_text = chunk.text.lower()
            overlap = sum(1 for tok in q_tokens if tok in lower_text)
            lexical_bonus = min(0.25, overlap * 0.04)
            reranked.append((chunk, round(min(1.0, base_score + lexical_bonus), 4)))

        reranked.sort(key=lambda x: x[1], reverse=True)
        return reranked[:top_k]
