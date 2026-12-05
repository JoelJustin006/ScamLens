import { useEffect, useState, useCallback } from 'react'
import {
  Activity,
  ShieldAlert,
  ArrowRight,
  Clock,
  FileSearch,
  Sparkles,
  Trash2,
  Eye,
  RefreshCw,
  Cpu,
  AlertTriangle,
  Loader2,
} from 'lucide-react'
import { SAMPLE_SCENARIOS } from '../data/samples'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export default function DashboardPage({
  health,
  onNavigate,
  onSelectSample,
  onOpenHistoryRecord,
}) {
  const [items, setItems] = useState([])
  const [stats, setStats] = useState({
    total: 0,
    by_risk_level: { Critical: 0, High: 0, Moderate: 0, Low: 0, Unscored: 0 },
    by_type: { message: 0, url: 0, qr: 0, phone: 0 },
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [confirmClear, setConfirmClear] = useState(false)
  const [busyId, setBusyId] = useState('')

  const fetchHistory = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE_URL}/api/history`, { credentials: 'include' })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.message || 'Unable to load analysis history.')
      }
      setItems(data.items || [])
      if (data.stats) {
        setStats(data.stats)
      }
    } catch (err) {
      setError(err.message || 'Unable to reach backend history API.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchHistory()
  }, [fetchHistory])

  const handleDeleteOne = async (id) => {
    setBusyId(id)
    setError('')
    try {
      const res = await fetch(`${API_BASE_URL}/api/history/${id}`, {
        method: 'DELETE',
        credentials: 'include',
      })
      if (!res.ok) {
        const data = await res.json().catch(() => null)
        throw new Error(data?.message || 'Failed to delete record.')
      }
      await fetchHistory()
    } catch (err) {
      setError(err.message || 'Failed to delete record.')
    } finally {
      setBusyId('')
    }
  }

  const handleClearAll = async () => {
    setLoading(true)
    setError('')
    try {
      const res = await fetch(`${API_BASE_URL}/api/history`, {
        method: 'DELETE',
        credentials: 'include',
      })
      if (!res.ok) {
        const data = await res.json().catch(() => null)
        throw new Error(data?.message || 'Failed to clear history.')
      }
      setConfirmClear(false)
      await fetchHistory()
    } catch (err) {
      setError(err.message || 'Failed to clear history.')
      setLoading(false)
    }
  }

  const total = stats.total || 0
  const riskCounts = stats.by_risk_level || {}
  const typeCounts = stats.by_type || {}

  return (
    <div className="dashboard-page">
      <div className="page-header">
        <div>
          <span className="section-tag">SQLite Threat Workspace</span>
          <h1>ScamLens Dashboard</h1>
          <p className="muted">
            Persistent analysis history, risk distribution, and LLM provider status.
          </p>
        </div>
        <div className="form-buttons">
          <button
            type="button"
            className="btn btn-glass"
            onClick={fetchHistory}
            disabled={loading}
          >
            <RefreshCw size={15} className={loading ? 'spin' : ''} />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onNavigate('analyze')}
          >
            <FileSearch size={16} />
            <span>New Analysis</span>
            <ArrowRight size={15} />
          </button>
        </div>
      </div>

      {error && (
        <div className="error-banner" role="alert" style={{ marginBottom: 20 }}>
          <AlertTriangle size={18} />
          <span>{error}</span>
        </div>
      )}

      {/* Primary Metrics */}
      <div className="metrics-grid">
        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Total Analyses</span>
            <Activity size={18} className="cyan" />
          </div>
          <div className="metric-value">{total}</div>
          <span className="metric-sub">Stored in SQLite history</span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Critical / High Risk</span>
            <ShieldAlert size={18} className="danger-icon" />
          </div>
          <div className="metric-value">{(riskCounts.Critical || 0) + (riskCounts.High || 0)}</div>
          <span className="metric-sub">
            {riskCounts.Critical || 0} Critical • {riskCounts.High || 0} High
          </span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Moderate Risk</span>
            <Clock size={18} className="warn-icon" />
          </div>
          <div className="metric-value">{riskCounts.Moderate || 0}</div>
          <span className="metric-sub">Requires manual verification</span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Low Risk</span>
            <Sparkles size={18} className="blue" />
          </div>
          <div className="metric-value">{riskCounts.Low || 0}</div>
          <span className="metric-sub">No major indicators triggered</span>
        </div>
      </div>

      {/* Input-Type Breakdown + LLM Provider Status */}
      <div className="two-col-grid">
        <section className="glass-card panel">
          <div className="panel-header">
            <h2>Analysis Breakdown by Input Type</h2>
          </div>
          <div className="type-counts-grid">
            <div className="type-stat">
              <span className="muted-sm">Messages</span>
              <strong>{typeCounts.message || 0}</strong>
            </div>
            <div className="type-stat">
              <span className="muted-sm">URLs</span>
              <strong>{typeCounts.url || 0}</strong>
            </div>
            <div className="type-stat">
              <span className="muted-sm">QR Scans</span>
              <strong>{typeCounts.qr || 0}</strong>
            </div>
            <div className="type-stat">
              <span className="muted-sm">Phone Numbers</span>
              <strong>{typeCounts.phone || 0}</strong>
            </div>
          </div>

          <div className="dist-list">
            {['Critical', 'High', 'Moderate', 'Low'].map((band) => {
              const count = riskCounts[band] || 0
              const pct = total > 0 ? Math.round((count / total) * 100) : 0
              return (
                <div key={band} className="dist-row">
                  <span className="dist-label">{band}</span>
                  <div className="dist-track">
                    <div
                      className={`dist-fill risk-${band.toLowerCase()}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="dist-val">{count}</span>
                </div>
              )
            })}
          </div>
        </section>

        <section className="glass-card panel">
          <div className="panel-header">
            <h2>LLM Provider Status</h2>
            <Cpu size={18} className="cyan" />
          </div>
          <dl className="kv-list">
            <div>
              <dt>Configured Provider</dt>
              <dd><code>{health?.llm_provider || 'rules'}</code></dd>
            </div>
            <div>
              <dt>Rule-Based Fallback</dt>
              <dd>{health?.llm_fallback_active ? 'Active (authoritative rules)' : 'Standby (rules authoritative for score)'}</dd>
            </div>
            <div>
              <dt>Ollama Service &amp; Model</dt>
              <dd>
                {health?.ollama_available ? 'Online' : 'Offline'} •{' '}
                <code>{health?.ollama_model || 'qwen2.5:3b'}</code>{' '}
                ({health?.ollama_model_installed ? 'installed' : 'not detected'})
              </dd>
            </div>
            <div>
              <dt>Groq API Configuration</dt>
              <dd>{health?.groq_configured ? 'Configured' : 'Not configured (optional)'}</dd>
            </div>
          </dl>
        </section>
      </div>

      {/* Recent History + Sample Scenarios */}
      <div className="dashboard-grid">
        <section className="glass-card panel">
          <div className="panel-header">
            <h2>Recent Analysis Activity</h2>
            {items.length > 0 && !confirmClear && (
              <button
                type="button"
                className="btn btn-glass btn-sm"
                onClick={() => setConfirmClear(true)}
              >
                <Trash2 size={14} />
                <span>Clear History</span>
              </button>
            )}
            {confirmClear && (
              <div className="form-buttons">
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={handleClearAll}
                >
                  Confirm Clear
                </button>
                <button
                  type="button"
                  className="btn btn-glass btn-sm"
                  onClick={() => setConfirmClear(false)}
                >
                  Cancel
                </button>
              </div>
            )}
          </div>

          {loading ? (
            <div className="empty-state">
              <Loader2 size={22} className="spin cyan" />
              <p>Loading analysis history...</p>
            </div>
          ) : items.length === 0 ? (
            <div className="empty-state">
              <p>No analyses saved in SQLite yet.</p>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => onNavigate('analyze')}
              >
                Run Your First Analysis
              </button>
            </div>
          ) : (
            <div className="history-list">
              {items.map((entry) => {
                const level = (entry.risk_level || 'Low').toLowerCase()
                return (
                  <div key={entry.id} className="history-item">
                    <div className="history-main">
                      <span className="history-snippet">{entry.sanitized_summary}</span>
                      <span className="history-meta">
                        {(entry.analysis_type || 'message').toUpperCase()} •{' '}
                        {new Date(entry.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="history-actions">
                      {entry.risk_score !== null && entry.risk_score !== undefined ? (
                        <span className={`risk-badge risk-${level}`}>
                          {entry.risk_score}/100 ({entry.risk_level})
                        </span>
                      ) : (
                        <span className="risk-badge">Scanned</span>
                      )}
                      <button
                        type="button"
                        className="icon-btn"
                        title="View Report"
                        onClick={() => onOpenHistoryRecord(entry.id)}
                      >
                        <Eye size={15} />
                      </button>
                      <button
                        type="button"
                        className="icon-btn danger"
                        title="Delete Record"
                        disabled={busyId === entry.id}
                        onClick={() => handleDeleteOne(entry.id)}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </section>

        <section className="glass-card panel">
          <div className="panel-header">
            <h2>Sample Scenarios</h2>
            <span className="muted-sm">Click to test in Analyzer</span>
          </div>
          <div className="samples-stack">
            {SAMPLE_SCENARIOS.map((sample) => (
              <button
                key={sample.id}
                type="button"
                className="sample-row"
                onClick={() => onSelectSample(sample)}
              >
                <div>
                  <strong>{sample.label}</strong>
                  <p>{sample.text}</p>
                </div>
                <ArrowRight size={16} className="cyan" />
              </button>
            ))}
          </div>
        </section>
      </div>
    </div>
  )
}
