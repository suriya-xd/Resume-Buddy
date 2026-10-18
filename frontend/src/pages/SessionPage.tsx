import { useEffect, useState, useRef, useCallback } from 'react';
import { useParams } from 'react-router-dom';
import {
  Download, RotateCcw, Edit3, Eye, AlertTriangle, CheckCircle,
  XCircle, ChevronDown, ChevronUp, Pencil, Check, X,
  ArrowRight, Plus, AlertCircle, Scale, Trash2, RefreshCw
} from 'lucide-react';
import { sessionsApi, type SessionDetail, type ChangeSummary, type JudgeAnalysis } from '../api/client';
import { PdfViewer } from '../components/PdfViewer';
import { LatexEditor } from '../components/LatexEditor';
import { AtsScoreRing } from '../components/AtsScoreRing';

type TabKey = 'preview' | 'changes' | 'ats' | 'guardrails';

const PIPELINE_STEPS = [
  { key: 'jd_analysis', label: 'JD Analysis' },
  { key: 'tailoring',   label: 'Tailoring Resume' },
  { key: 'guardrails',  label: 'Guardrail Checks' },
  { key: 'compile',     label: 'LaTeX Compile' },
  { key: 'done',        label: 'Complete' },
];

function PipelineProgress({ events }: { events: Array<{ event: string; data: any }> }) {
  const completedSteps = new Set<string>();
  let activeStep: string | null = null;

  for (const ev of events) {
    if (ev.event === 'progress' || ev.event === 'done') {
      const step = ev.data?.step;
      if (step?.endsWith('_done')) {
        completedSteps.add(step.replace('_done', ''));
      } else if (step) {
        activeStep = step;
      }
    }
    if (ev.event === 'done') {
      PIPELINE_STEPS.forEach(s => completedSteps.add(s.key));
      activeStep = null;
    }
    if (ev.event === 'error') {
      activeStep = null;
    }
  }

  const latestMessage = events.findLast(e => e.event === 'progress')?.data?.message || '';

  return (
    <div className="card" style={{ maxWidth: 440, margin: '0 auto' }}>
      <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 20, textAlign: 'center' }}>
        Pipeline Running...
      </div>

      <div className="pipeline-steps">
        {PIPELINE_STEPS.map((step, idx) => {
          const done = completedSteps.has(step.key);
          const active = !done && activeStep && (
            step.key === activeStep ||
            (activeStep === 'repair' && step.key === 'compile')
          );

          return (
            <div key={step.key} className="pipeline-step">
              <div className="pipeline-step-indicator">
                <div className={`pipeline-step-dot ${done ? 'done' : active ? 'active' : 'pending'}`}>
                  {done ? <Check size={12} /> : active ? <div className="spinner" style={{ width: 12, height: 12 }} /> : <span style={{ fontSize: 10 }}>{idx + 1}</span>}
                </div>
                {idx < PIPELINE_STEPS.length - 1 && <div className="pipeline-step-line" />}
              </div>
              <div style={{ paddingTop: 4 }}>
                <div style={{
                  fontSize: 13.5, fontWeight: 600,
                  color: done ? 'var(--accent-emerald)' : active ? 'var(--text-accent)' : 'var(--text-muted)'
                }}>
                  {step.label}
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {latestMessage && (
        <div style={{
          marginTop: 16, padding: '10px 14px',
          background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)',
          fontSize: 12.5, color: 'var(--text-secondary)',
          fontStyle: 'italic',
        }}>
          {latestMessage}
        </div>
      )}
    </div>
  );
}

function ChangesTab({
  sessionId,
  changes,
  gaps,
  judgeAnalysis,
  onSessionUpdated,
}: {
  sessionId: number;
  changes: ChangeSummary[];
  gaps: string[];
  judgeAnalysis?: JudgeAnalysis | null;
  onSessionUpdated: () => void;
}) {
  const [expanded, setExpanded] = useState<Set<number>>(new Set([0]));
  const [addingGap, setAddingGap] = useState<string | null>(null);
  const [removingPointId, setRemovingPointId] = useState<string | null>(null);
  const [runningJudge, setRunningJudge] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const toggle = (id: number) => {
    setExpanded(prev => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  };

  const handleAddSkill = async (gapText: string) => {
    setAddingGap(gapText);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const { data } = await sessionsApi.addGap(sessionId, gapText);
      setFeedback(`✓ ${data.message || `Added "${gapText}" to resume`}`);
      onSessionUpdated();
    } catch (e: any) {
      setErrorMsg(`✗ ${e.response?.data?.detail || e.message || 'Failed to add skill'}`);
    } finally {
      setAddingGap(null);
      setTimeout(() => setFeedback(null), 5000);
    }
  };

  const handleRemovePoint = async (point: { id: string; section: string; point_text: string; reason: string }) => {
    const pointKey = point.id || point.point_text;
    setRemovingPointId(pointKey);
    setFeedback(null);
    setErrorMsg(null);
    try {
      const { data } = await sessionsApi.removePoint(sessionId, point.point_text, point.id, point.reason);
      setFeedback(`✓ ${data.message || 'Removed point from resume'}${data.ats_after ? ` (ATS: ${data.ats_after}%)` : ''}`);
      onSessionUpdated();
    } catch (e: any) {
      setErrorMsg(`✗ ${e.response?.data?.detail || e.message || 'Failed to remove point'}`);
    } finally {
      setRemovingPointId(null);
      setTimeout(() => setFeedback(null), 5000);
    }
  };

  const handleRunJudge = async () => {
    setRunningJudge(true);
    setFeedback(null);
    setErrorMsg(null);
    try {
      await sessionsApi.runJudge(sessionId);
      setFeedback('✓ Judge agent review completed');
      onSessionUpdated();
    } catch (e: any) {
      setErrorMsg(`✗ ${e.response?.data?.detail || e.message || 'Failed to run judge agent'}`);
    } finally {
      setRunningJudge(false);
      setTimeout(() => setFeedback(null), 5000);
    }
  };

  const hasAnyContent = changes.length > 0 || gaps.length > 0 || !!judgeAnalysis;

  return (
    <div style={{ padding: 24, maxWidth: 960, margin: '0 auto' }}>
      {/* Global Alerts */}
      {feedback && (
        <div className="alert alert-success" style={{ marginBottom: 16 }}>
          <CheckCircle size={15} />
          {feedback}
        </div>
      )}

      {errorMsg && (
        <div className="alert alert-error" style={{ marginBottom: 16 }}>
          <AlertCircle size={15} />
          {errorMsg}
        </div>
      )}

      {/* ── 1. Judge Agent Section ── */}
      <div style={{
        marginBottom: 32, padding: 20,
        background: 'var(--bg-elevated)', borderRadius: 'var(--radius-lg)',
        border: '1px solid var(--border-subtle)',
        boxShadow: '0 2px 8px rgba(0,0,0,0.04)'
      }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, flexWrap: 'wrap', gap: 12 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              width: 36, height: 36, borderRadius: 'var(--radius-md)',
              background: 'rgba(168, 85, 247, 0.15)', display: 'flex',
              alignItems: 'center', justifyContent: 'center', color: 'var(--accent-purple)'
            }}>
              <Scale size={20} />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                Judge Agent Review
                <span className="badge badge-purple" style={{ fontSize: 10, fontWeight: 600 }}>JD Relevance Auditor</span>
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                Audits your resume against the JD to identify points that are irrelevant or distracting
              </div>
            </div>
          </div>

          <button
            className="btn btn-sm btn-secondary"
            onClick={handleRunJudge}
            disabled={runningJudge}
            style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}
            id="run-judge-btn"
          >
            {runningJudge ? (
              <>
                <div className="spinner" style={{ width: 12, height: 12 }} />
                <span>Judging...</span>
              </>
            ) : (
              <>
                <RefreshCw size={13} />
                <span>{judgeAnalysis ? 'Re-run Judge Review' : 'Run Judge Review'}</span>
              </>
            )}
          </button>
        </div>

        {judgeAnalysis ? (
          <div>
            {judgeAnalysis.overall_critique && (
              <div style={{
                padding: '12px 16px', background: 'var(--bg-surface)',
                borderRadius: 'var(--radius-md)', borderLeft: '3px solid var(--accent-purple)',
                fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5, marginBottom: 16
              }}>
                <strong style={{ color: 'var(--text-primary)', display: 'block', marginBottom: 4 }}>
                  Judge's Assessment:
                </strong>
                {judgeAnalysis.overall_critique}
              </div>
            )}

            {judgeAnalysis.irrelevant_points && judgeAnalysis.irrelevant_points.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ fontSize: 12.5, fontWeight: 600, color: 'var(--accent-rose)', display: 'flex', alignItems: 'center', gap: 6, marginBottom: 4 }}>
                  <AlertTriangle size={14} />
                  <span>{judgeAnalysis.irrelevant_points.length} Irrelevant Point{judgeAnalysis.irrelevant_points.length !== 1 ? 's' : ''} Flagged:</span>
                </div>

                {judgeAnalysis.irrelevant_points.map((pt, idx) => (
                  <div
                    key={pt.id || idx}
                    style={{
                      background: 'var(--bg-surface)', padding: '14px 16px',
                      borderRadius: 'var(--radius-md)', border: '1px solid rgba(244, 63, 94, 0.25)',
                      display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 16
                    }}
                  >
                    <div style={{ flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 6 }}>
                        <span className="badge badge-amber" style={{ fontSize: 10 }}>
                          {pt.section || 'Resume Point'}
                        </span>
                      </div>
                      <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)', marginBottom: 6, lineHeight: 1.4 }}>
                        "{pt.point_text}"
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text-muted)', lineHeight: 1.4 }}>
                        <strong style={{ color: 'var(--accent-amber)' }}>Why irrelevant: </strong>
                        {pt.reason}
                      </div>
                    </div>

                    <button
                      className="btn btn-sm"
                      style={{
                        background: 'rgba(244, 63, 94, 0.1)', color: 'var(--accent-rose)',
                        border: '1px solid rgba(244, 63, 94, 0.3)', flexShrink: 0,
                        display: 'inline-flex', alignItems: 'center', gap: 6
                      }}
                      onClick={() => handleRemovePoint(pt)}
                      disabled={removingPointId !== null}
                      id={`remove-point-btn-${idx}`}
                    >
                      {removingPointId === (pt.id || pt.point_text) ? (
                        <>
                          <div className="spinner" style={{ width: 12, height: 12 }} />
                          <span>Removing...</span>
                        </>
                      ) : (
                        <>
                          <Trash2 size={13} />
                          <span>Remove from Resume</span>
                        </>
                      )}
                    </button>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{
                display: 'flex', alignItems: 'center', gap: 8,
                padding: '10px 14px', background: 'rgba(16, 185, 129, 0.1)',
                borderRadius: 'var(--radius-md)', color: 'var(--accent-emerald)', fontSize: 12.5
              }}>
                <CheckCircle size={15} />
                <span>No irrelevant points found! All content in this resume is relevant to the target JD.</span>
              </div>
            )}
          </div>
        ) : (
          <div style={{
            padding: 16, textAlign: 'center', background: 'var(--bg-surface)',
            borderRadius: 'var(--radius-md)', color: 'var(--text-muted)', fontSize: 13
          }}>
            Click <strong>Run Judge Review</strong> to analyze your resume and flag points that are irrelevant to the job description.
          </div>
        )}
      </div>

      {/* ── 2. Tailoring Changes Made ── */}
      {changes.length > 0 && (
        <div style={{ marginBottom: 32 }}>
          <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 16 }}>
            {changes.length} Change{changes.length !== 1 ? 's' : ''} Made During Tailoring
          </div>
          {changes.map((c) => (
            <div key={c.id} className="change-card">
              <div
                className="change-section-label"
                style={{ cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', userSelect: 'none' }}
                onClick={() => toggle(c.id)}
              >
                <span>
                  <span style={{ marginRight: 8 }}>§</span>
                  {c.section || 'General'}
                  {c.keyword && (
                    <span className="badge badge-purple" style={{ marginLeft: 8, fontSize: 10 }}>
                      {c.keyword}
                    </span>
                  )}
                </span>
                {expanded.has(c.id) ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
              </div>
              {expanded.has(c.id) && (
                <>
                  <div className="change-diff">
                    <div className="change-before">{c.before_text || '(empty)'}</div>
                    <div className="change-after">{c.after_text || '(empty)'}</div>
                  </div>
                  {c.reason && (
                    <div className="change-reason">
                      <span style={{ color: 'var(--accent-primary)', flexShrink: 0 }}>→</span>
                      {c.reason}
                    </div>
                  )}
                </>
              )}
            </div>
          ))}
        </div>
      )}

      {/* ── 3. Identified Gaps ── */}
      {gaps.length > 0 && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <div style={{ fontWeight: 700, fontSize: 15 }}>
              {gaps.length} Gap{gaps.length !== 1 ? 's' : ''} Identified
            </div>
            <span style={{ fontSize: 12, color: 'var(--text-muted)' }}>
              Click below to add any skill you possess
            </span>
          </div>

          <div className="alert alert-info" style={{ marginBottom: 16 }}>
            These JD requirements were not found in your source resume and were excluded by default for truthfulness. If you possess any of these skills, click <strong>Add to Resume</strong> to have AI naturally integrate it.
          </div>

          {gaps.map((gap, i) => (
            <div key={i} style={{
              display: 'flex', justifyContent: 'space-between', alignItems: 'center',
              padding: '12px 16px', background: 'var(--bg-elevated)', borderRadius: 'var(--radius-md)',
              marginBottom: 8, border: '1px solid var(--border-subtle)', gap: 16,
            }}>
              <div style={{ display: 'flex', gap: 10, alignItems: 'flex-start' }}>
                <span style={{ color: 'var(--accent-sky)', marginTop: 2, flexShrink: 0 }}>◌</span>
                <span style={{ fontSize: 13, color: 'var(--text-secondary)', lineHeight: 1.5 }}>{gap}</span>
              </div>
              <button
                className="btn btn-sm btn-secondary"
                style={{ flexShrink: 0, display: 'inline-flex', alignItems: 'center', gap: 6 }}
                onClick={() => handleAddSkill(gap)}
                disabled={addingGap !== null}
                id={`add-gap-btn-${i}`}
              >
                {addingGap === gap ? (
                  <>
                    <div className="spinner" style={{ width: 12, height: 12 }} />
                    <span>Adding...</span>
                  </>
                ) : (
                  <>
                    <Plus size={13} />
                    <span>Add to Resume</span>
                  </>
                )}
              </button>
            </div>
          ))}
        </div>
      )}

      {!hasAnyContent && (
        <div style={{ padding: 24, color: 'var(--text-muted)', textAlign: 'center' }}>
          No changes or judge recommendations recorded
        </div>
      )}
    </div>
  );
}

function AtsTab({ session }: { session: SessionDetail }) {
  const matched = session.ats_matched_keywords ?? [];
  const missing = session.ats_missing_keywords ?? [];
  const warnings = session.ats_format_warnings ?? [];

  return (
    <div style={{ padding: 24 }}>
      {/* Score comparison */}
      <div style={{ display: 'flex', gap: 40, justifyContent: 'center', marginBottom: 32, flexWrap: 'wrap' }}>
        {session.ats_before != null && (
          <div style={{ textAlign: 'center' }}>
            <AtsScoreRing score={session.ats_before} label="Before" size={120} />
            <div style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 8 }}>Source Resume</div>
          </div>
        )}
        {session.ats_after != null && (
          <>
            <div style={{ display: 'flex', alignItems: 'center', color: 'var(--text-muted)' }}>
              <ArrowRight size={24} />
            </div>
            <div style={{ textAlign: 'center' }}>
              <AtsScoreRing score={session.ats_after} label="After" size={120} />
              <div style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 8 }}>Tailored Resume</div>
            </div>
          </>
        )}
      </div>

      {/* Keyword lists */}
      <div className="grid-2">
        <div>
          <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 10, color: 'var(--accent-emerald)' }}>
            ✓ Matched Keywords ({matched.length})
          </div>
          <div>
            {matched.map((kw) => (
              <span key={kw} className="keyword-chip matched">{kw}</span>
            ))}
            {matched.length === 0 && <span style={{ color: 'var(--text-muted)', fontSize: 13 }}>None</span>}
          </div>
        </div>
        <div>
          <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 10, color: 'var(--accent-rose)' }}>
            ✗ Missing Keywords ({missing.length})
          </div>
          <div>
            {missing.map((kw) => (
              <span key={kw} className="keyword-chip missing">{kw}</span>
            ))}
            {missing.length === 0 && <span style={{ color: 'var(--text-muted)', fontSize: 13 }}>None — great!</span>}
          </div>
        </div>
      </div>

      {/* Format warnings */}
      {warnings.length > 0 && (
        <div style={{ marginTop: 24 }}>
          <div style={{ fontWeight: 600, fontSize: 13, marginBottom: 10, color: 'var(--accent-amber)' }}>
            ⚠ ATS Format Warnings
          </div>
          {warnings.map((w, i) => (
            <div key={i} className="flag-item">
              <AlertTriangle size={15} className="flag-icon" />
              <span className="flag-text">{w}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function GuardrailsTab({ session }: { session: SessionDetail }) {
  const flags = session.guardrail_flags ?? [];

  if (!flags.length) {
    return (
      <div style={{ padding: 24 }}>
        <div className="alert alert-success">
          <CheckCircle size={16} />
          All guardrail checks passed. No suspicious content was detected.
        </div>
      </div>
    );
  }

  const typeLabels: Record<string, string> = {
    preamble: 'Preamble Modified',
    macro: 'Unknown Macro',
    new_number: 'New Number',
    new_entity: 'New Entity',
    new_skill: 'New Skill/Tool',
    change_inconsistency: 'Change Inconsistency',
  };

  return (
    <div style={{ padding: 24 }}>
      <div className="alert alert-warning" style={{ marginBottom: 16 }}>
        <AlertTriangle size={16} />
        <div>
          <strong>{flags.length} guardrail flag{flags.length !== 1 ? 's' : ''} detected.</strong>
          {' '}Review carefully — these may indicate fabricated content.
        </div>
      </div>
      {flags.map((f) => (
        <div key={f.id} className="flag-item">
          <AlertTriangle size={15} className="flag-icon" />
          <div>
            <div style={{ fontWeight: 600, fontSize: 12, marginBottom: 2, color: 'var(--accent-amber)' }}>
              {typeLabels[f.type] ?? f.type}
            </div>
            <div className="flag-value">{f.value}</div>
            <div className="flag-text" style={{ marginTop: 2 }}>{f.note}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

export function SessionPage() {
  const { id } = useParams<{ id: string }>();
  const sessionId = Number(id);

  const [session, setSession] = useState<SessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [sseEvents, setSseEvents] = useState<Array<{ event: string; data: any }>>([]);
  const [tab, setTab] = useState<TabKey>('preview');
  const [viewMode, setViewMode] = useState<'preview' | 'editor'>('preview');
  const [editedLatex, setEditedLatex] = useState('');
  const [compiling, setCompiling] = useState(false);
  const [compileFeedback, setCompileFeedback] = useState<string | null>(null);
  const [previewTimestamp, setPreviewTimestamp] = useState<number>(Date.now());
  const [renaming, setRenaming] = useState(false);
  const [newName, setNewName] = useState('');
  const [saving, setSaving] = useState(false);

  const esRef = useRef<EventSource | null>(null);

  const fetchSession = useCallback(async () => {
    try {
      const { data } = await sessionsApi.get(sessionId);
      setSession(data);
      setEditedLatex(data.output_latex ?? '');
    } catch (e: any) {
      setError(e.message || 'Failed to load session');
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    fetchSession();
  }, [fetchSession]);

  // SSE for running sessions
  useEffect(() => {
    if (session?.status === 'running') {
      const es = new EventSource(sessionsApi.eventsUrl(sessionId));
      esRef.current = es;

      es.addEventListener('progress', (e) => {
        setSseEvents(prev => [...prev, { event: 'progress', data: JSON.parse(e.data) }]);
      });

      es.addEventListener('done', (e) => {
        setSseEvents(prev => [...prev, { event: 'done', data: JSON.parse(e.data) }]);
        es.close();
        fetchSession();
      });

      es.addEventListener('error', (e: any) => {
        const data = e.data ? JSON.parse(e.data) : {};
        setSseEvents(prev => [...prev, { event: 'error', data }]);
        es.close();
        fetchSession();
      });

      es.onerror = () => {
        // Reconnect handled by browser; but if session done, close
        setTimeout(fetchSession, 2000);
      };

      return () => { es.close(); };
    }
  }, [session?.status, sessionId, fetchSession]);

  const handleRecompile = async () => {
    if (!editedLatex) return;
    setCompiling(true);
    setCompileFeedback(null);
    try {
      // First save the edited latex
      await sessionsApi.patch(sessionId, { output_latex: editedLatex });
      const { data } = await sessionsApi.compile(sessionId);
      if (data.success) {
        setCompileFeedback('✓ Compiled successfully');
        setPreviewTimestamp(Date.now());
        await fetchSession();
      } else {
        setCompileFeedback(`✗ Compile error:\n${data.error_log}`);
      }
    } catch (e: any) {
      setCompileFeedback(`✗ ${e.message}`);
    } finally {
      setCompiling(false);
    }
  };

  const handleRevert = async () => {
    if (!confirm('Revert to the original LLM output? Your manual edits will be lost.')) return;
    await sessionsApi.revert(sessionId);
    await fetchSession();
    setPreviewTimestamp(Date.now());
  };

  const handleRename = async () => {
    if (!newName.trim()) return;
    setSaving(true);
    try {
      await sessionsApi.patch(sessionId, { name: newName });
      await fetchSession();
      setRenaming(false);
    } finally {
      setSaving(false);
    }
  };

  const handleDownload = (format: 'pdf' | 'docx') => {
    window.open(sessionsApi.downloadUrl(sessionId, format), '_blank');
  };

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100vh' }}>
        <div className="spinner" style={{ width: 32, height: 32 }} />
      </div>
    );
  }

  if (error) {
    return (
      <div style={{ padding: 40 }}>
        <div className="alert alert-error">{error}</div>
      </div>
    );
  }

  if (!session) return null;

  const isRunning = session.status === 'running';
  const isReady = session.status === 'ready';
  const isFailed = session.status === 'failed';

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh' }}>
      {/* Header */}
      <div className="page-header" style={{ padding: '20px 32px' }}>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className={`status-dot ${session.status}`} />
            {renaming ? (
              <div className="flex items-center gap-2">
                <input
                  className="form-input"
                  value={newName}
                  onChange={e => setNewName(e.target.value)}
                  onKeyDown={e => { if (e.key === 'Enter') handleRename(); if (e.key === 'Escape') setRenaming(false); }}
                  autoFocus
                  style={{ width: 280 }}
                />
                <button className="btn btn-sm btn-primary" onClick={handleRename} disabled={saving}>
                  <Check size={13} />
                </button>
                <button className="btn btn-sm btn-ghost" onClick={() => setRenaming(false)}>
                  <X size={13} />
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <h1 style={{ fontSize: 18, fontWeight: 700 }}>{session.name}</h1>
                <button
                  className="btn btn-icon btn-ghost btn-sm"
                  onClick={() => { setRenaming(true); setNewName(session.name); }}
                  title="Rename"
                >
                  <Pencil size={13} />
                </button>
              </div>
            )}
          </div>

          {isReady && (
            <div className="flex gap-2">
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => handleDownload('pdf')}
                id="download-pdf-btn"
              >
                <Download size={13} />
                PDF
              </button>
              <button
                className="btn btn-secondary btn-sm"
                onClick={() => handleDownload('docx')}
                id="download-docx-btn"
              >
                <Download size={13} />
                DOCX
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Running state */}
      {isRunning && (
        <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 40 }}>
          <PipelineProgress events={sseEvents} />
        </div>
      )}

      {/* Failed state */}
      {isFailed && (
        <div style={{ padding: 32 }}>
          <div className="alert alert-error" style={{ marginBottom: 16 }}>
            <XCircle size={16} style={{ flexShrink: 0 }} />
            <div>
              <strong>Pipeline failed</strong>
              {session.error_log && (
                <pre style={{
                  marginTop: 8, fontSize: 11, whiteSpace: 'pre-wrap',
                  background: 'rgba(0,0,0,0.3)', padding: 8, borderRadius: 4,
                  maxHeight: 200, overflow: 'auto'
                }}>
                  {session.error_log}
                </pre>
              )}
            </div>
          </div>
          {session.output_latex && (
            <div>
              <div style={{ fontWeight: 600, marginBottom: 12 }}>Manual repair (editor)</div>
              <div style={{ height: 400, borderRadius: 'var(--radius-lg)', overflow: 'hidden' }}>
                <LatexEditor
                  value={editedLatex}
                  onChange={setEditedLatex}
                  height={400}
                />
              </div>
              <button className="btn btn-primary mt-4" onClick={handleRecompile} disabled={compiling}>
                {compiling ? <><div className="spinner" />Compiling...</> : 'Recompile'}
              </button>
              {compileFeedback && (
                <div className={`alert mt-4 ${compileFeedback.startsWith('✓') ? 'alert-success' : 'alert-error'}`}>
                  <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12 }}>{compileFeedback}</pre>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Ready state */}
      {isReady && (
        <>
          {/* Tabs */}
          <div style={{ padding: '12px 32px', borderBottom: '1px solid var(--border-subtle)', background: 'var(--bg-surface)' }}>
            <div className="tabs" style={{ maxWidth: 560 }}>
              {([
                { key: 'preview', label: '📄 Preview / Editor' },
                {
                  key: 'changes',
                  label: `✏️ Changes & Judge (${session.changes.length}${session.judge_analysis?.irrelevant_points?.length ? ` · ⚖️ ${session.judge_analysis.irrelevant_points.length}` : ''})`
                },
                { key: 'ats',     label: '📊 ATS Score' },
                { key: 'guardrails', label: `🛡 Guardrails ${session.guardrail_flags.length > 0 ? `(${session.guardrail_flags.length})` : ''}` },
              ] as const).map(t => (
                <button
                  key={t.key}
                  className={`tab ${tab === t.key ? 'active' : ''}`}
                  onClick={() => setTab(t.key as TabKey)}
                  id={`tab-${t.key}`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {/* Tab content */}
          <div style={{ flex: 1, overflow: 'auto' }}>
            {tab === 'preview' && (
              <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
                {/* Toolbar */}
                <div style={{
                  display: 'flex', gap: 8, padding: '12px 32px',
                  borderBottom: '1px solid var(--border-subtle)', alignItems: 'center',
                  flexWrap: 'wrap',
                }}>
                  <div className="tabs" style={{ padding: 0, background: 'none', gap: 4 }}>
                    <button
                      className={`btn btn-sm ${viewMode === 'preview' ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => setViewMode('preview')}
                    >
                      <Eye size={13} /> Preview
                    </button>
                    <button
                      className={`btn btn-sm ${viewMode === 'editor' ? 'btn-primary' : 'btn-secondary'}`}
                      onClick={() => { setViewMode('editor'); setEditedLatex(session.output_latex ?? ''); }}
                    >
                      <Edit3 size={13} /> Editor
                    </button>
                  </div>

                  {viewMode === 'editor' && (
                    <>
                      <button
                        className="btn btn-sm btn-primary"
                        onClick={handleRecompile}
                        disabled={compiling}
                        id="recompile-btn"
                      >
                        {compiling ? <><div className="spinner" style={{ width: 12, height: 12 }} />Compiling...</> : 'Recompile'}
                      </button>
                      <button
                        className="btn btn-sm btn-ghost"
                        onClick={handleRevert}
                        id="revert-btn"
                      >
                        <RotateCcw size={13} /> Revert to LLM output
                      </button>
                    </>
                  )}

                  {compileFeedback && (
                    <span style={{
                      fontSize: 12, padding: '4px 10px',
                      background: compileFeedback.startsWith('✓') ? 'rgba(16,185,129,0.1)' : 'rgba(244,63,94,0.1)',
                      borderRadius: 'var(--radius-sm)',
                      color: compileFeedback.startsWith('✓') ? 'var(--accent-emerald)' : 'var(--accent-rose)',
                      fontFamily: 'monospace',
                    }}>
                      {compileFeedback.split('\n')[0]}
                    </span>
                  )}
                </div>

                <div style={{ flex: 1, padding: '16px 32px' }}>
                  {viewMode === 'preview' ? (
                    <PdfViewer
                      pdfUrl={`${sessionsApi.previewUrl(sessionId)}?t=${previewTimestamp}`}
                      height="calc(100vh - 280px)"
                    />
                  ) : (
                    <div style={{ height: 'calc(100vh - 280px)', borderRadius: 'var(--radius-lg)', overflow: 'hidden' }}>
                      <LatexEditor
                        value={editedLatex}
                        onChange={setEditedLatex}
                        height="100%"
                      />
                    </div>
                  )}
                </div>
              </div>
            )}

            {tab === 'changes' && (
              <ChangesTab
                sessionId={sessionId}
                changes={session.changes}
                gaps={session.gaps ?? []}
                judgeAnalysis={session.judge_analysis}
                onSessionUpdated={() => {
                  fetchSession();
                  setPreviewTimestamp(Date.now());
                }}
              />
            )}

            {tab === 'ats' && (
              <AtsTab session={session} />
            )}

            {tab === 'guardrails' && (
              <GuardrailsTab session={session} />
            )}
          </div>
        </>
      )}
    </div>
  );
}
