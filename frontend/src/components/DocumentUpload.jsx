import React, { useState } from 'react';
import { FileText, Upload } from 'lucide-react';
import { uploadPdf } from '../api';

export default function DocumentUpload({ documents, selectedDocId, onSelectDoc, onUploaded }) {
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');

  async function handleFileChange(e) {
    const input = e.target;
    const file = input.files?.[0];
    if (!file) return;
    setUploading(true);
    setError('');
    try {
      const meta = await uploadPdf(file);
      onUploaded(meta);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      input.value = '';
    }
  }

  return (
    <div className="card">
      <h2>Indexed Filings</h2>
      <label className="btn" style={{ marginBottom: 12 }}>
        <Upload size={16} />
        {uploading ? 'Indexing PDF...' : 'Upload PDF Filing'}
        <input
          type="file"
          accept=".pdf"
          onChange={handleFileChange}
          disabled={uploading}
          style={{ display: 'none' }}
        />
      </label>
      {error && <p className="error-text">{error}</p>}

      {documents.length === 0 ? (
        <p style={{ color: '#64748b', fontSize: '0.88rem' }}>No documents indexed yet.</p>
      ) : (
        documents.map((doc) => (
          <div
            key={doc.doc_id}
            className={`doc-item ${selectedDocId === doc.doc_id ? 'selected' : ''}`}
            onClick={() => onSelectDoc(doc.doc_id)}
          >
            <div style={{ fontWeight: 600, fontSize: '0.9rem', display: 'flex', gap: 6, alignItems: 'center' }}>
              <FileText size={14} /> {doc.filename}
            </div>
            <div style={{ fontSize: '0.78rem', color: '#475569' }}>
              {doc.num_pages} pages &bull; {doc.num_chunks} vector chunks
            </div>
          </div>
        ))
      )}
    </div>
  );
}
