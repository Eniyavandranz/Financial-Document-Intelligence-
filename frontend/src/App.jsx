import React, { useEffect, useState } from 'react';
import { BarChart3, MessageSquare, Table2 } from 'lucide-react';
import { fetchHealth, listDocuments } from './api';
import DocumentUpload from './components/DocumentUpload';
import ChatPanel from './components/ChatPanel';
import MetricsExtractor from './components/MetricsExtractor';
import EvalDashboard from './components/EvalDashboard';

export default function App() {
  const [health, setHealth] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState('');
  const [activeTab, setActiveTab] = useState('qa');
  const [loadError, setLoadError] = useState('');

  useEffect(() => {
    fetchHealth().then(setHealth).catch(() => {});
    listDocuments()
      .then((docs) => {
        setDocuments(docs);
        if (docs.length > 0) setSelectedDocId(docs[0].doc_id);
      })
      .catch(() => setLoadError('Cannot reach the backend. Check that it is running and VITE_API_BASE_URL is correct.'));
  }, []);

  function handleUploaded(meta) {
    setDocuments((prev) => [meta, ...prev]);
    setSelectedDocId(meta.doc_id);
  }

  return (
    <div className="app-shell">
      <div className="header">
        <div>
          <h1>Financial Document Intelligence &amp; Knowledge Assistant</h1>
          <p>RAG Retrieval &bull; Structured KPI Extraction &bull; Human Oversight Citations</p>
        </div>
        {health && (
          <span className="badge">
            Status: {health.status.toUpperCase()} ({health.llm_mode})
          </span>
        )}
      </div>

      {loadError && <p className="error-text">{loadError}</p>}

      <div className="tabs">
        <button className={`tab-btn ${activeTab === 'qa' ? 'active' : ''}`} onClick={() => setActiveTab('qa')}>
          <MessageSquare size={15} /> Knowledge Assistant (RAG)
        </button>
        <button
          className={`tab-btn ${activeTab === 'metrics' ? 'active' : ''}`}
          onClick={() => setActiveTab('metrics')}
        >
          <Table2 size={15} /> Structured Metrics &amp; Oversight
        </button>
        <button className={`tab-btn ${activeTab === 'eval' ? 'active' : ''}`} onClick={() => setActiveTab('eval')}>
          <BarChart3 size={15} /> Evaluation Benchmarks
        </button>
      </div>

      {activeTab === 'eval' ? (
        <EvalDashboard />
      ) : (
        <div className="grid-layout">
          <DocumentUpload
            documents={documents}
            selectedDocId={selectedDocId}
            onSelectDoc={setSelectedDocId}
            onUploaded={handleUploaded}
          />
          {activeTab === 'qa' ? (
            <ChatPanel selectedDocId={selectedDocId} />
          ) : (
            <MetricsExtractor selectedDocId={selectedDocId} />
          )}
        </div>
      )}
    </div>
  );
}
