import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Trash2, ArrowRight, Search } from 'lucide-react';
import { sessionsApi, type SessionSummary } from '../api/client';
import { AtsScoreRing } from '../components/AtsScoreRing';

function formatDate(iso: string) {
  try {
    return new Date(iso + 'Z').toLocaleDateString('en-GB', {
      day: 'numeric', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export function HistoryPage() {
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const navigate = useNavigate();

  const load = async () => {
    try {
      const { data } = await sessionsApi.list();
      setSessions(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const handleDelete = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (!confirm('Delete this session? This cannot be undone.')) return;
    await sessionsApi.delete(id);
    setSessions(prev => prev.filter(s => s.id !== id));
  };

  const filtered = sessions.filter(s =>
    s.name.toLowerCase().includes(search.toLowerCase())
  );

  const statusConfig: Record<string, { label: string; color: string }> = {
    ready: { label: 'Ready', color: 'badge-green' },
    running: { label: 'Running', color: 'badge-amber' },
    failed: { label: 'Failed', color: 'badge-red' },
  };

  return (
    <div>
      <div className="page-header">
        <h1>Session History</h1>
        <p>All your previous optimization sessions</p>
      </div>

      <div style={{ padding: '24px 40px' }}>
        {/* Search */}
        <div style={{ position: 'relative', maxWidth: 360, marginBottom: 24 }}>
          <Search size={14} style={{
            position: 'absolute', left: 12, top: '50%', transform: 'translateY(-50%)',
            color: 'var(--text-muted)',
          }} />
          <input
            className="form-input"
            style={{ paddingLeft: 36 }}
            placeholder="Search sessions..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            id="history-search-input"
          />
        </div>

        {loading && (
          <div style={{ textAlign: 'center', padding: 40 }}>
            <div className="spinner" style={{ margin: '0 auto' }} />
          </div>
        )}

        {!loading && filtered.length === 0 && (
          <div style={{
            textAlign: 'center', padding: 60,
            color: 'var(--text-muted)', fontSize: 15,
          }}>
            {search ? 'No sessions match your search.' : 'No sessions yet. Create your first one!'}
          </div>
        )}

        {filtered.map((session) => {
          const sc = statusConfig[session.status];
          const improved = session.ats_before != null && session.ats_after != null
            ? session.ats_after - session.ats_before
            : null;

          return (
            <div
              key={session.id}
              className="session-item"
              onClick={() => navigate(`/sessions/${session.id}`)}
              id={`session-item-${session.id}`}
            >
              {/* Status dot */}
              <div className={`status-dot ${session.status}`} />

              {/* Info */}
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontWeight: 600, fontSize: 14, marginBottom: 3 }} className="truncate">
                  {session.name}
                </div>
                <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                  {formatDate(session.created_at)}
                </div>
              </div>

              {/* ATS scores */}
              {session.ats_before != null && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexShrink: 0 }}>
                  <AtsScoreRing score={session.ats_before} label="Before" size={56} />
                  {session.ats_after != null && (
                    <>
                      <ArrowRight size={14} color="var(--text-muted)" />
                      <AtsScoreRing score={session.ats_after} label="After" size={56} />
                    </>
                  )}
                  {improved != null && (
                    <div style={{
                      fontSize: 12, fontWeight: 700,
                      color: improved >= 0 ? 'var(--accent-emerald)' : 'var(--accent-rose)',
                      minWidth: 40, textAlign: 'right',
                    }}>
                      {improved >= 0 ? '+' : ''}{improved.toFixed(0)}%
                    </div>
                  )}
                </div>
              )}

              {/* Status badge */}
              <span className={`badge ${sc.color}`} style={{ flexShrink: 0 }}>
                {sc.label}
              </span>

              {/* Delete */}
              <button
                className="btn btn-icon btn-ghost"
                onClick={(e) => handleDelete(e, session.id)}
                title="Delete session"
                id={`delete-session-${session.id}`}
                style={{ flexShrink: 0 }}
              >
                <Trash2 size={14} color="var(--text-muted)" />
              </button>

              <ArrowRight size={14} color="var(--text-muted)" style={{ flexShrink: 0 }} />
            </div>
          );
        })}
      </div>
    </div>
  );
}
