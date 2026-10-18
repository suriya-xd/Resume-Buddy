import { useCallback, useState } from 'react';
import { Upload, FileText, AlertCircle } from 'lucide-react';
import { resumeApi, type UploadResponse } from '../api/client';

interface Props {
  onSuccess: (result: UploadResponse) => void;
}

export function UploadDropzone({ onSuccess }: Props) {
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [fileName, setFileName] = useState<string | null>(null);

  const handleFile = useCallback(async (file: File) => {
    if (!file.name.endsWith('.tex')) {
      setError('Only .tex files are accepted');
      return;
    }
    setLoading(true);
    setError(null);
    setWarnings([]);
    setFileName(file.name);
    try {
      const { data } = await resumeApi.upload(file);
      if (data.ats_format_warnings?.length > 0) {
        setWarnings(data.ats_format_warnings);
      }
      onSuccess(data);
    } catch (e: any) {
      setError(e.response?.data?.detail || e.message || 'Upload failed');
    } finally {
      setLoading(false);
    }
  }, [onSuccess]);

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  }, [handleFile]);

  const onInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  };

  return (
    <div>
      <label
        className={`dropzone ${dragging ? 'dragging' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        style={{ display: 'block', cursor: 'pointer' }}
      >
        <input
          type="file"
          accept=".tex"
          onChange={onInputChange}
          style={{ display: 'none' }}
          id="resume-upload-input"
        />
        <div className="dropzone-icon">
          {loading ? (
            <div className="spinner" />
          ) : (
            <FileText size={28} color="var(--accent-primary)" />
          )}
        </div>

        <div style={{ fontSize: 18, fontWeight: 700, marginBottom: 8 }}>
          {loading ? 'Uploading and compiling...' : 'Drop your LaTeX resume here'}
        </div>
        <div style={{ color: 'var(--text-muted)', fontSize: 14 }}>
          {loading
            ? (fileName ? `Processing ${fileName}` : 'Please wait...')
            : 'Drag & drop a .tex file, or click to browse'
          }
        </div>

        {!loading && (
          <div style={{
            marginTop: 24, display: 'inline-flex', alignItems: 'center', gap: 8,
            background: 'var(--bg-elevated)', padding: '8px 20px', borderRadius: 'var(--radius-full)',
            border: '1px solid var(--border-default)', fontSize: 13, color: 'var(--text-secondary)'
          }}>
            <Upload size={14} />
            Select .tex file
          </div>
        )}
      </label>

      {error && (
        <div className="alert alert-error mt-4">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 1 }} />
          <div>{error}</div>
        </div>
      )}

      {warnings.length > 0 && (
        <div className="alert alert-warning mt-4">
          <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 1 }} />
          <div>
            <div style={{ fontWeight: 600, marginBottom: 4 }}>ATS Format Warnings</div>
            <ul style={{ paddingLeft: 16, fontSize: 12 }}>
              {warnings.map((w, i) => <li key={i}>{w}</li>)}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
