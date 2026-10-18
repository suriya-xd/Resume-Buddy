import { useEffect, useState } from 'react';
import { CheckCircle, AlertTriangle, RefreshCw } from 'lucide-react';
import { resumeApi, type SourceResume, type ResumeVersion, type UploadResponse } from '../api/client';
import { UploadDropzone } from '../components/UploadDropzone';
import { PdfViewer } from '../components/PdfViewer';

export function SourceResumePage() {
  const [resume, setResume] = useState<SourceResume | null>(null);
  const [versions, setVersions] = useState<ResumeVersion[]>([]);
  const [loading, setLoading] = useState(true);
  const [replacing, setReplacing] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);

  const load = async () => {
    try {
      const [resRes, verRes] = await Promise.allSettled([
        resumeApi.get(),
        resumeApi.versions(),
      ]);
      if (resRes.status === 'fulfilled') setResume(resRes.value.data);
      if (verRes.status === 'fulfilled') setVersions(verRes.value.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleUploadSuccess = (result: UploadResponse) => {
    setUploadResult(result);
    setReplacing(false);
    load();
  };

  function formatDate(iso: string) {
    try {
      return new Date(iso + 'Z').toLocaleDateString('en-GB', {
        day: 'numeric', month: 'short', year: 'numeric',
        hour: '2-digit', minute: '2-digit',
      });
    } catch { return iso; }
  }

  if (loading) {
    return <div style={{ padding: 40, textAlign: 'center' }}><div className="spinner" style={{ margin: '0 auto' }} /></div>;
  }

  return (
    <div>
      <div className="page-header">
        <h1>Source Resume</h1>
        <p>Your LaTeX resume that is tailored for each session</p>
      </div>

      <div style={{ padding: '24px 40px', maxWidth: 900 }}>
        {uploadResult && !replacing && (
          <div className="alert alert-success mb-6">
            <CheckCircle size={16} />
            Resume v{uploadResult.version} uploaded successfully.
            {uploadResult.ats_format_warnings.length > 0 && (
              <span style={{ marginLeft: 8 }}>
                {uploadResult.ats_format_warnings.length} ATS warning(s).
              </span>
            )}
          </div>
        )}

        {resume && !replacing ? (
          <div className="grid-2">
            {/* Info card */}
            <div className="card">
              <div className="card-header">
                <div className="card-title">Active Source Resume</div>
                <span className="badge badge-green">v{resume.version}</span>
              </div>

              <div style={{ marginBottom: 16 }}>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 4 }}>Filename</div>
                <div style={{ fontFamily: 'monospace', fontSize: 13 }}>{resume.filename}</div>
              </div>

              <div style={{ marginBottom: 20 }}>
                <div style={{ fontSize: 12, color: 'var(--text-muted)', marginBottom: 4 }}>Uploaded</div>
                <div style={{ fontSize: 13 }}>{formatDate(resume.created_at)}</div>
              </div>

              {resume.ats_format_warnings.length > 0 && (
                <div style={{ marginBottom: 20 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--accent-amber)', marginBottom: 8 }}>
                    ⚠ ATS Format Warnings
                  </div>
                  {resume.ats_format_warnings.map((w, i) => (
                    <div key={i} style={{
                      display: 'flex', gap: 8, fontSize: 12,
                      color: 'var(--text-secondary)', marginBottom: 4,
                    }}>
                      <AlertTriangle size={12} color="var(--accent-amber)" style={{ flexShrink: 0, marginTop: 1 }} />
                      {w}
                    </div>
                  ))}
                </div>
              )}

              <button
                className="btn btn-secondary w-full"
                onClick={() => setReplacing(true)}
                id="replace-resume-btn"
              >
                <RefreshCw size={14} />
                Replace Source Resume
              </button>

              {/* Version history */}
              {versions.length > 1 && (
                <>
                  <div className="divider" />
                  <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 8, color: 'var(--text-muted)' }}>
                    VERSION HISTORY
                  </div>
                  {versions.map((v) => (
                    <div key={v.id} style={{
                      display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                      padding: '8px 0', borderBottom: '1px solid var(--border-subtle)',
                    }}>
                      <div>
                        <div style={{ fontSize: 12, fontWeight: 600 }}>
                          v{v.version} {v.is_active && <span className="badge badge-green" style={{ marginLeft: 4, fontSize: 10 }}>active</span>}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{v.filename}</div>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>{formatDate(v.created_at)}</div>
                    </div>
                  ))}
                </>
              )}
            </div>

            {/* PDF preview */}
            <div>
              <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 10 }}>Preview</div>
              <PdfViewer pdfUrl={resumeApi.previewUrl()} height={600} />
            </div>
          </div>
        ) : (
          <div>
            {replacing && (
              <div className="flex items-center justify-between mb-6">
                <div style={{ fontWeight: 600 }}>Upload New Resume</div>
                <button className="btn btn-ghost btn-sm" onClick={() => setReplacing(false)}>
                  Cancel
                </button>
              </div>
            )}
            <UploadDropzone onSuccess={handleUploadSuccess} />
          </div>
        )}
      </div>
    </div>
  );
}
