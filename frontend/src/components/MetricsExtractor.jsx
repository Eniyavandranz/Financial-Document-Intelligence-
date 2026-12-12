import React, { useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { extractMetrics, submitOversight } from '../api';

export default function MetricsExtractor({ selectedDocId }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!selectedDocId) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    extractMetrics(selectedDocId)
      .then((res) => !cancelled && setData(res))
      .catch((err) => !cancelled && setError(err.message))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [selectedDocId]);

  async function handleReview(metricId, status) {
    try {
      await submitOversight({
        item_id: metricId,
        doc_id: selectedDocId,
        item_type: 'metric',
        status,
        reviewer: 'Financial Analyst',
      });
      setData((prev) => ({
        ...prev,
        metrics: prev.metrics.map((m) =>
          m.metric_id === metricId ? { ...m, verification_status: status } : m
        ),
      }));
    } catch (err) {
      setError(err.message);
    }
  }

  function exportJson() {
    if (!data) return;
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${data.doc_id}_extracted_metrics.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
        <div>
          <h2 style={{ marginBottom: 2 }}>Structured Financial Extraction &amp; Human Oversight</h2>
          {data && (
            <span style={{ fontSize: '0.82rem', color: '#475569' }}>
              {data.company_name} &bull; {data.reporting_period} &bull; Mode: {data.mode} ({data.latency_ms} ms)
            </span>
          )}
        </div>
        <button className="btn-outline" onClick={exportJson} disabled={!data}>
          <Download size={13} style={{ verticalAlign: '-2px', marginRight: 4 }} />
          Export JSON
        </button>
      </div>

      {error && <p className="error-text">{error}</p>}

      {loading ? (
        <p>Extracting financial KPIs via tool calling...</p>
      ) : !data ? (
        <p>Select a document to extract structured financial metrics.</p>
      ) : (
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              <th>Value</th>
              <th>YoY</th>
              <th>Source Citation</th>
              <th>Oversight</th>
            </tr>
          </thead>
          <tbody>
            {data.metrics.map((m) => (
              <tr key={m.metric_id}>
                <td>
                  <strong>{m.name}</strong>
                  <div style={{ fontSize: '0.75rem', color: '#64748b' }}>Conf: {(m.confidence * 100).toFixed(0)}%</div>
                </td>
                <td><strong>{m.value}</strong></td>
                <td>{m.yoy_change || '\u2014'}</td>
                <td style={{ maxWidth: 320 }}>
                  <span className="badge" style={{ marginBottom: 4 }}>Page {m.page_number}</span>
                  <div style={{ fontSize: '0.8rem', color: '#475569' }}>&ldquo;{m.source_excerpt}&rdquo;</div>
                </td>
                <td>
                  <div style={{ marginBottom: 6 }}>
                    <span className={`status-${m.verification_status}`}>{m.verification_status.toUpperCase()}</span>
                  </div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <button className="btn-outline" onClick={() => handleReview(m.metric_id, 'verified')}>
                      Verify
                    </button>
                    <button className="btn-outline" onClick={() => handleReview(m.metric_id, 'flagged')}>
                      Flag
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
