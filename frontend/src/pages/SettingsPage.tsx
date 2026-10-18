import { useEffect, useState } from 'react';
import { Save, RotateCcw, ChevronDown, ChevronUp, Check, Eye, EyeOff } from 'lucide-react';
import { settingsApi, promptsApi, type Settings, type PromptDetail } from '../api/client';

const PROMPT_KINDS = [
  { key: 'jd_analysis', label: 'JD Analysis Prompt', desc: 'Used to extract structured information from the job description (Pass 1)' },
  { key: 'tailor', label: 'Tailoring Prompt', desc: 'Used to modify the resume body to match the JD (Pass 2)' },
  { key: 'repair', label: 'Repair Prompt', desc: 'Used to fix LaTeX compilation errors' },
] as const;

function PromptEditor({ kind, label, desc }: { kind: string; label: string; desc: string }) {
  const [detail, setDetail] = useState<PromptDetail | null>(null);
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [showVersions, setShowVersions] = useState(false);

  const load = async () => {
    const { data } = await promptsApi.get(kind);
    setDetail(data);
    setContent(data.active?.content ?? '');
    setLoading(false);
  };

  useEffect(() => { load(); }, [kind]);

  const handleSave = async () => {
    setSaving(true);
    setFeedback(null);
    try {
      await promptsApi.save(kind, content);
      await load();
      setFeedback('✓ Saved as new version');
    } catch (e: any) {
      setFeedback(`✗ ${e.response?.data?.detail || e.message}`);
    } finally {
      setSaving(false);
      setTimeout(() => setFeedback(null), 3000);
    }
  };

  const handleRestore = async (version: number) => {
    if (!confirm(`Restore version ${version}? A new version will be created.`)) return;
    await promptsApi.restore(kind, version);
    await load();
  };

  if (loading) return <div className="spinner" style={{ margin: '16px auto' }} />;

  return (
    <div className="card mb-6">
      <div className="card-header">
        <div>
          <div className="card-title">{label}</div>
          <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>{desc}</div>
        </div>
        {detail?.active && (
          <span className="badge badge-purple">v{detail.active.version}</span>
        )}
      </div>

      <textarea
        className="form-textarea"
        value={content}
        onChange={(e) => setContent(e.target.value)}
        style={{ minHeight: 200, fontFamily: "'JetBrains Mono', monospace", fontSize: 12.5 }}
        id={`prompt-${kind}-textarea`}
      />

      <div className="flex items-center justify-between mt-4 gap-3" style={{ flexWrap: 'wrap' }}>
        <div className="flex gap-2">
          <button
            className="btn btn-primary btn-sm"
            onClick={handleSave}
            disabled={saving}
            id={`save-prompt-${kind}`}
          >
            {saving ? <><div className="spinner" style={{ width: 12, height: 12 }} />Saving...</> : <><Save size={13} />Save New Version</>}
          </button>
          {feedback && (
            <span style={{
              fontSize: 12, padding: '4px 10px',
              background: feedback.startsWith('✓') ? 'rgba(16,185,129,0.1)' : 'rgba(244,63,94,0.1)',
              borderRadius: 'var(--radius-sm)',
              color: feedback.startsWith('✓') ? 'var(--accent-emerald)' : 'var(--accent-rose)',
            }}>
              {feedback}
            </span>
          )}
        </div>

        {(detail?.versions?.length ?? 0) > 1 && (
          <button
            className="btn btn-ghost btn-sm"
            onClick={() => setShowVersions(!showVersions)}
          >
            {showVersions ? <ChevronUp size={13} /> : <ChevronDown size={13} />}
            Version history ({detail!.versions.length})
          </button>
        )}
      </div>

      {showVersions && (
        <div style={{ marginTop: 16, borderTop: '1px solid var(--border-subtle)', paddingTop: 12 }}>
          {detail!.versions.map((v) => (
            <div key={v.id} style={{
              display: 'flex', alignItems: 'center', gap: 10,
              padding: '8px 0', borderBottom: '1px solid var(--border-subtle)',
            }}>
              <div style={{ flex: 1 }}>
                <div style={{ fontSize: 12, fontWeight: 600 }}>
                  v{v.version}
                  {v.is_active && <span className="badge badge-green" style={{ marginLeft: 6, fontSize: 10 }}>active</span>}
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>
                  {new Date(v.created_at + 'Z').toLocaleString()}
                </div>
                <div style={{ fontSize: 11, color: 'var(--text-muted)', marginTop: 2, fontFamily: 'monospace' }}>
                  {v.content_preview}
                </div>
              </div>
              {!v.is_active && (
                <button
                  className="btn btn-ghost btn-sm"
                  onClick={() => handleRestore(v.version)}
                >
                  <RotateCcw size={12} />
                  Restore
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function SettingsPage() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<Record<string, string>>({});
  const [showKey, setShowKey] = useState(false);
  const [apiKeyDraft, setApiKeyDraft] = useState('');

  const load = async () => {
    const { data } = await settingsApi.getAll();
    setSettings(data);
    setLoading(false);
  };

  useEffect(() => { load(); }, []);

  const handleSave = async (key: string, value: string) => {
    setSaving(key);
    try {
      await settingsApi.update(key, value);
      setFeedback(prev => ({ ...prev, [key]: '✓ Saved' }));
      await load();
    } catch (e: any) {
      setFeedback(prev => ({ ...prev, [key]: `✗ ${e.message}` }));
    } finally {
      setSaving(null);
      setTimeout(() => setFeedback(prev => ({ ...prev, [key]: '' })), 3000);
    }
  };

  if (loading || !settings) {
    return <div style={{ padding: 40 }}><div className="spinner" /></div>;
  }

  return (
    <div>
      <div className="page-header">
        <h1>Settings</h1>
        <p>Configure your API key, models, and preferences</p>
      </div>

      <div style={{ padding: '24px 40px', maxWidth: 760 }}>
        {/* API & Models */}
        <div className="card mb-6">
          <div className="card-title" style={{ marginBottom: 20 }}>Gemini API Configuration</div>

          <div className="form-group mb-4">
            <label className="form-label">API Key</label>
            <div style={{ display: 'flex', gap: 8 }}>
              <div style={{ flex: 1, position: 'relative' }}>
                <input
                  type={showKey ? 'text' : 'password'}
                  className="form-input"
                  placeholder="AIza..."
                  value={apiKeyDraft}
                  onChange={e => setApiKeyDraft(e.target.value)}
                  id="api-key-input"
                />
                <button
                  className="btn btn-icon btn-ghost"
                  style={{ position: 'absolute', right: 4, top: '50%', transform: 'translateY(-50%)' }}
                  onClick={() => setShowKey(!showKey)}
                  type="button"
                >
                  {showKey ? <EyeOff size={14} /> : <Eye size={14} />}
                </button>
              </div>
              <button
                className="btn btn-primary"
                onClick={() => handleSave('gemini_api_key', apiKeyDraft)}
                disabled={saving === 'gemini_api_key'}
                id="save-api-key-btn"
              >
                <Save size={14} />
                Save
              </button>
            </div>
            {settings.gemini_api_key === '***' && (
              <div style={{ fontSize: 12, color: 'var(--accent-emerald)', marginTop: 4 }}>
                ✓ API key is configured
              </div>
            )}
            <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 4 }}>
              Get your key from{' '}
              <a href="https://aistudio.google.com/" target="_blank" rel="noreferrer"
                style={{ color: 'var(--accent-primary)' }}>
                aistudio.google.com
              </a>
            </div>
          </div>

          {[
            { key: 'gemini_model_pass1', label: 'Model: JD Analysis (Pass 1)', val: settings.gemini_model_pass1 },
            { key: 'gemini_model_pass2', label: 'Model: Tailoring (Pass 2)', val: settings.gemini_model_pass2 },
            { key: 'gemini_model_repair', label: 'Model: Repair', val: settings.gemini_model_repair },
          ].map(({ key, label, val }) => (
            <div className="form-group mb-4" key={key}>
              <label className="form-label">{label}</label>
              <div style={{ display: 'flex', gap: 8 }}>
                <input
                  className="form-input"
                  defaultValue={val}
                  id={`setting-${key}`}
                  onBlur={e => { if (e.target.value !== val) handleSave(key, e.target.value); }}
                />
                {feedback[key] && (
                  <span style={{
                    alignSelf: 'center', fontSize: 12,
                    color: feedback[key].startsWith('✓') ? 'var(--accent-emerald)' : 'var(--accent-rose)',
                  }}>
                    {feedback[key]}
                  </span>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Preferences */}
        <div className="card mb-6">
          <div className="card-title" style={{ marginBottom: 20 }}>Export Preferences</div>
          <div className="form-group">
            <label className="form-label">Filename Prefix</label>
            <div style={{ display: 'flex', gap: 8 }}>
              <input
                className="form-input"
                defaultValue={settings.filename_prefix}
                id="filename-prefix-input"
                placeholder="Suriya"
                style={{ maxWidth: 240 }}
                onBlur={e => { if (e.target.value !== settings.filename_prefix) handleSave('filename_prefix', e.target.value); }}
              />
              <span style={{ alignSelf: 'center', fontSize: 12, color: 'var(--text-muted)' }}>
                → {settings.filename_prefix}_Resume_SessionName.pdf
              </span>
            </div>
          </div>
        </div>

        {/* Prompt Editors */}
        <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 20 }}>LLM Prompts</div>
        <div className="alert alert-info mb-6">
          <Check size={16} />
          <div>
            Editing prompts changes tailoring style only. JSON schemas and guardrail rules are hardcoded for safety.
          </div>
        </div>

        {PROMPT_KINDS.map(p => (
          <PromptEditor key={p.key} kind={p.key} label={p.label} desc={p.desc} />
        ))}
      </div>
    </div>
  );
}
