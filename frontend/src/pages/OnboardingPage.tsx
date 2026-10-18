import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, CheckCircle } from 'lucide-react';
import { UploadDropzone } from '../components/UploadDropzone';
import { PdfViewer } from '../components/PdfViewer';
import type { UploadResponse } from '../api/client';

interface OnboardingPageProps {
  onComplete?: () => void;
}

export function OnboardingPage({ onComplete }: OnboardingPageProps) {
  const [result, setResult] = useState<UploadResponse | null>(null);
  const navigate = useNavigate();

  const handleContinue = () => {
    if (onComplete) {
      onComplete();
    }
    navigate('/new');
  };

  return (
    <div style={{
      minHeight: '100vh',
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      padding: '40px 24px',
      background: 'var(--bg-base)',
    }}>
      {/* Hero */}
      <div style={{ textAlign: 'center', marginBottom: 48, maxWidth: 560 }}>
        <div style={{
          display: 'inline-flex', alignItems: 'center', gap: 8,
          background: 'var(--accent-glow)', border: '1px solid var(--border-active)',
          borderRadius: 'var(--radius-full)', padding: '6px 16px',
          fontSize: 12, fontWeight: 600, color: 'var(--text-accent)',
          marginBottom: 24, letterSpacing: '0.04em',
        }}>
          ⚡ AI-POWERED RESUME OPTIMIZER
        </div>
        <h1 style={{
          fontSize: 42, fontWeight: 800, letterSpacing: '-0.03em',
          background: 'linear-gradient(135deg, #f0f2f8 30%, #a78bfa 100%)',
          WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent',
          backgroundClip: 'text', lineHeight: 1.15, marginBottom: 16,
        }}>
          Tailor your resume to<br />any job description
        </h1>
        <p style={{ color: 'var(--text-secondary)', fontSize: 16, lineHeight: 1.7 }}>
          Upload your LaTeX resume once. Get an ATS-optimized, truthfully tailored version
          for every role — in seconds.
        </p>
      </div>

      {!result ? (
        <div style={{ width: '100%', maxWidth: 580 }}>
          <UploadDropzone onSuccess={setResult} />

          {/* Feature pills */}
          <div style={{
            display: 'flex', flexWrap: 'wrap', gap: 10, justifyContent: 'center', marginTop: 32
          }}>
            {[
              '✓ LaTeX source preserved',
              '✓ One-page guaranteed',
              '✓ ATS keyword scoring',
              '✓ Truthfulness guardrails',
            ].map((f) => (
              <div key={f} style={{
                padding: '5px 14px', borderRadius: 'var(--radius-full)',
                background: 'var(--bg-elevated)', border: '1px solid var(--border-subtle)',
                fontSize: 12, color: 'var(--text-secondary)',
              }}>
                {f}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div style={{ width: '100%', maxWidth: 700 }}>
          <div className="alert alert-success mb-6">
            <CheckCircle size={16} style={{ flexShrink: 0 }} />
            <div>
              <strong>Resume uploaded successfully!</strong> Version {result.version} is now active.
              {result.ats_format_warnings.length > 0 && (
                <div style={{ marginTop: 6, fontSize: 12 }}>
                  ⚠️ {result.ats_format_warnings.length} ATS format warning(s) detected.
                </div>
              )}
            </div>
          </div>

          <div style={{ marginBottom: 24 }}>
            <PdfViewer pdfBase64={result.pdf_base64} height={500} />
          </div>

          <button
            className="btn btn-primary btn-lg w-full"
            onClick={handleContinue}
            id="onboarding-continue-btn"
          >
            Continue to Optimizer
            <ArrowRight size={18} />
          </button>
        </div>
      )}
    </div>
  );
}
