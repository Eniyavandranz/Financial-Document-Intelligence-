const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

async function request(path, options) {
  const res = await fetch(`${API_BASE}${path}`, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') detail = body.detail;
    } catch {
      /* non-JSON error body */
    }
    throw new Error(detail);
  }
  return res.json();
}

const jsonPost = (path, body) =>
  request(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });

export const fetchHealth = () => request('/health');

export const listDocuments = () => request('/api/documents');

export function uploadPdf(file) {
  const formData = new FormData();
  formData.append('file', file);
  return request('/api/documents/upload', { method: 'POST', body: formData });
}

export const queryAssistant = (question, docId) =>
  jsonPost('/api/query', { question, doc_id: docId || null, top_k: 4 });

export const extractMetrics = (docId) => jsonPost('/api/extract', { doc_id: docId });

export const submitOversight = (payload) => jsonPost('/api/oversight/review', payload);

export const runEvalBenchmark = () => request('/api/eval/run');
