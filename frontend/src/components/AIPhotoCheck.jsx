import React, { useEffect, useRef, useState } from 'react';
import { AlertCircle, ScanFace, Upload, ShieldAlert } from 'lucide-react';
import { api } from '../api';

const MAX_BYTES = 10 * 1024 * 1024;
const TYPES = ['image/jpeg', 'image/png', 'image/webp'];

export default function AIPhotoCheck() {
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState('');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  const chooseFile = (nextFile) => {
    setError('');
    setResult(null);
    if (!nextFile) return;
    if (!TYPES.includes(nextFile.type)) {
      if (preview) URL.revokeObjectURL(preview);
      setPreview('');
      setFile(null);
      setError('Choose a JPEG, PNG, or WEBP image.');
      return;
    }
    if (nextFile.size > MAX_BYTES) {
      if (preview) URL.revokeObjectURL(preview);
      setPreview('');
      setFile(null);
      setError('Image must be 10 MB or smaller.');
      return;
    }
    if (preview) URL.revokeObjectURL(preview);
    setFile(nextFile);
    setPreview(URL.createObjectURL(nextFile));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!file) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      setResult(await api.checkAiImage(file));
    } catch (err) {
      setError(err.message || 'The image check failed.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">AI Photo Check</h1>
          <p className="page-desc">Check whether a photo appears AI-generated using a local image classification model.</p>
        </div>
      </div>

      <div className="grid-2">
        <section className="card">
          <h2 className="card-title">
            <ScanFace size={20} style={{ color: 'var(--primary)' }} />
            <span>Select a photo</span>
          </h2>
          <form onSubmit={handleSubmit}>
            <input
              ref={inputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(event) => chooseFile(event.target.files?.[0])}
              style={{ display: 'none' }}
              disabled={loading}
            />
            <button
              type="button"
              className="upload-dropzone"
              onClick={() => inputRef.current?.click()}
              disabled={loading}
              style={{ width: '100%', cursor: 'pointer', color: 'inherit', font: 'inherit' }}
            >
              {preview ? (
                <img src={preview} alt="Selected photo preview" style={{ maxHeight: 240, maxWidth: '100%', objectFit: 'contain', borderRadius: 8 }} />
              ) : (
                <>
                  <Upload size={36} className="upload-icon" />
                  <span className="upload-text">Choose a photo to check</span>
                  <span style={{ fontSize: '0.75rem', color: '#64748b' }}>JPEG, PNG, or WEBP · up to 10 MB</span>
                </>
              )}
            </button>
            {file && <p className="upload-text" style={{ marginTop: '0.75rem' }}>{file.name}</p>}
            <button className="btn-primary" type="submit" style={{ width: '100%', marginTop: '1rem' }} disabled={!file || loading}>
              {loading ? 'Checking image…' : 'Check if AI-generated'}
            </button>
          </form>
          {error && <div className="error-banner" style={{ marginTop: '1rem' }}><AlertCircle size={16} /><span>{error}</span></div>}
        </section>

        <section className="card">
          <h2 className="card-title">
            <ShieldAlert size={20} style={{ color: result ? 'var(--status-warning)' : 'var(--status-neutral)' }} />
            <span>Model result</span>
          </h2>
          {result ? (
            <div aria-live="polite">
              <div style={{ fontSize: '1.6rem', fontWeight: 700, margin: '1.5rem 0 0.5rem' }}>{result.label}</div>
              <p style={{ color: '#64748b' }}>Model confidence: {(result.confidence * 100).toFixed(1)}%</p>
              <p style={{ color: '#64748b' }}>AI-generated score: {(result.ai_probability * 100).toFixed(1)}%</p>
              <div className="match-bar-bg" role="meter" aria-label="AI-generated score" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(result.ai_probability * 100)}>
                <div className="match-bar-fill" style={{ width: `${result.ai_probability * 100}%`, backgroundColor: 'var(--status-warning)' }} />
              </div>
              <p style={{ fontSize: '0.75rem', color: '#64748b', marginTop: '1rem' }}>{result.model}</p>
              <p style={{ fontSize: '0.8rem', color: '#64748b' }}>{result.caveat}</p>
            </div>
          ) : (
            <p style={{ color: '#64748b', padding: '2rem 0' }}>Upload a photo to see the model’s result and score.</p>
          )}
        </section>
      </div>
    </div>
  );
}
