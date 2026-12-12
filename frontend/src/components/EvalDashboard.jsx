import React, { useEffect, useState } from 'react';
import { runEvalBenchmark } from '../api';

export default function EvalDashboard() {
  const [summary, setSummary] = useState(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');

  async function triggerEval() {
    setRunning(true);
    setError('');
    try {
      setSummary(await runEvalBenchmark());
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  }

  useEffect(() => {
    triggerEval();
  }, []);

  const passClass = (ok) => (ok ? 'status-verified' : 'status-flagged');

  return (
    <div className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
        <h2 style={{ marginBottom: 0 }}>Automated Evaluation Benchmarks</h2>
        <button className="btn" onClick={triggerEval} disabled={running}>
          {running ? 'Running Suite...' : 'Re-run Benchmark'}
        </button>
      </div>

      {error && <p className="error-text">{error}</p>}

      {summary && (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="label">Retrieval Recall@3</div>
              <div className="val">{(summary.retrieval_recall_at_k * 100).toFixed(0)}%</div>
            </div>
            <div className="kpi-card">
              <div className="label">Citation Groundedness</div>
              <div className="val">{(summary.citation_groundedness * 100).toFixed(0)}%</div>
            </div>
            <div className="kpi-card">
              <div className="label">Extraction Accuracy</div>
              <div className="val">{(summary.metric_extraction_accuracy * 100).toFixed(0)}%</div>
            </div>
            <div className="kpi-card">
              <div className="label">Avg Query Latency</div>
              <div className="val">{summary.avg_latency_ms} ms</div>
            </div>
          </div>

          <table>
            <thead>
              <tr>
                <th>Case</th>
                <th>Question</th>
                <th>Expected</th>
                <th>Recall</th>
                <th>Grounded</th>
                <th>Extraction</th>
              </tr>
            </thead>
            <tbody>
              {summary.details.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td>
                  <td>{row.question}</td>
                  <td>{row.expected_value} (p.{row.expected_page})</td>
                  <td className={passClass(row.recall_pass)}>{row.recall_pass ? 'PASS' : 'FAIL'}</td>
                  <td className={passClass(row.grounded_pass)}>{row.grounded_pass ? 'PASS' : 'FAIL'}</td>
                  <td className={passClass(row.extraction_pass)}>{row.extraction_pass ? 'PASS' : 'FAIL'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}
