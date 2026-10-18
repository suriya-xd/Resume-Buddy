import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Zap, AlertCircle, Lightbulb } from 'lucide-react';
import { sessionsApi } from '../api/client';

export function NewSessionPage() {
  const [jdText, setJdText] = useState('');
  const [name, setName] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!jdText.trim()) {
      setError('Please paste a job description');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const { data } = await sessionsApi.create(jdText, name || undefined);
      navigate(`/sessions/${data.id}`);
    } catch (e: any) {
      setError(e.response?.data?.detail || e.message || 'Failed to create session');
      setLoading(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <h1>New Session</h1>
        <p>Paste a job description to tailor your resume for it</p>
      </div>

      <div style={{ padding: '32px 40px', maxWidth: 760 }}>
        <form onSubmit={handleSubmit}>
          <div className="form-group mb-6">
            <label className="form-label" htmlFor="session-name-input">
              Session Name <span style={{ color: 'var(--text-muted)' }}>(optional)</span>
            </label>
            <input
              id="session-name-input"
              className="form-input"
              type="text"
              placeholder="e.g. Senior SWE at Stripe · Oct 2026"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </div>

          <div className="form-group mb-6">
            <label className="form-label" htmlFor="jd-textarea">
              Job Description <span style={{ color: 'var(--accent-rose)' }}>*</span>
            </label>
            <textarea
              id="jd-textarea"
              className="form-textarea"
              placeholder="Paste the full job description here — the more detail, the better the tailoring..."
              value={jdText}
              onChange={(e) => setJdText(e.target.value)}
              style={{ minHeight: 320, fontFamily: 'inherit' }}
            />
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
              <span>Plain text only — do not paste PDFs or HTML</span>
              <span>{jdText.length.toLocaleString()} chars</span>
            </div>
          </div>

          {error && (
            <div className="alert alert-error mb-6">
              <AlertCircle size={16} style={{ flexShrink: 0 }} />
              {error}
            </div>
          )}

          {/* Tips */}
          <div className="card" style={{ marginBottom: 24, background: 'rgba(139,92,246,0.06)', borderColor: 'var(--border-active)' }}>
            <div className="flex gap-3 items-center" style={{ marginBottom: 8 }}>
              <Lightbulb size={15} color="var(--accent-primary)" />
              <span style={{ fontWeight: 600, fontSize: 13, color: 'var(--text-accent)' }}>Tips for best results</span>
            </div>
            <ul style={{ fontSize: 12.5, color: 'var(--text-secondary)', paddingLeft: 16, lineHeight: 2 }}>
              <li>Include the full JD — requirements, responsibilities, and nice-to-haves</li>
              <li>The tailoring is balanced — your actual experience won't be fabricated</li>
              <li>Compilation and AI processing takes ~30–60 seconds</li>
            </ul>
          </div>

          <button
            type="submit"
            className="btn btn-primary btn-lg w-full"
            disabled={loading || !jdText.trim()}
            id="optimize-btn"
          >
            {loading ? (
              <>
                <div className="spinner" />
                Starting pipeline...
              </>
            ) : (
              <>
                <Zap size={18} />
                Optimise Resume
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
}
