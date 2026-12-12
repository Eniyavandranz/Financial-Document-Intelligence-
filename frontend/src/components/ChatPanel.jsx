import React, { useState } from 'react';
import { queryAssistant } from '../api';

const SAMPLE_QUESTIONS = [
  'What was the total revenue and YoY growth in Q4 2025?',
  'What were the operating cash flow and free cash flow figures?',
  'Summarize the company debt position and liquidity outlook.',
];

export default function ChatPanel({ selectedDocId }) {
  const [question, setQuestion] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [history, setHistory] = useState([]);

  async function handleAsk(qText) {
    const q = (qText ?? question).trim();
    if (!q || loading) return;
    setLoading(true);
    setError('');
    try {
      const response = await queryAssistant(q, selectedDocId);
      setHistory((prev) => [{ question: q, response }, ...prev]);
      setQuestion('');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="card">
      <h2>Knowledge Assistant (RAG with Page Citations)</h2>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
        {SAMPLE_QUESTIONS.map((sq) => (
          <button key={sq} className="btn-outline" onClick={() => handleAsk(sq)} disabled={loading}>
            {sq}
          </button>
        ))}
      </div>

      <div className="input-row">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleAsk()}
          placeholder="Ask about revenue, margins, guidance, or risk factors..."
        />
        <button className="btn" onClick={() => handleAsk()} disabled={loading}>
          {loading ? 'Searching...' : 'Ask'}
        </button>
      </div>
      {error && <p className="error-text" style={{ marginTop: 8 }}>{error}</p>}

      <div style={{ marginTop: 18 }}>
        {history.map((item, idx) => (
          <div key={idx} style={{ marginBottom: 18, paddingBottom: 14, borderBottom: '1px solid #e2e8f0' }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Q: {item.question}</div>
            <div style={{ marginBottom: 8 }}>{item.response.answer}</div>
            <div style={{ fontSize: '0.78rem', color: '#475569', marginBottom: 6 }}>
              Confidence: {(item.response.confidence * 100).toFixed(0)}% &bull; Mode: {item.response.mode} &bull;{' '}
              {item.response.latency_ms} ms
            </div>
            {item.response.citations.map((cit) => (
              <div key={cit.chunk_id} className="citation-box">
                <strong>
                  {cit.doc_name} &mdash; Page {cit.page_number}
                </strong>{' '}
                (similarity: {cit.score})
                <div style={{ color: '#334155', marginTop: 3 }}>&ldquo;{cit.excerpt}&rdquo;</div>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
