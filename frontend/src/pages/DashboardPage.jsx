import {
  Activity,
  ShieldAlert,
  ArrowRight,
  Clock,
  FileSearch,
  Sparkles,
} from 'lucide-react'
import { SAMPLE_SCENARIOS } from '../data/samples'

export default function DashboardPage({
  analyses,
  onNavigate,
  onSelectSample,
  onViewAnalysis,
}) {
  const total = analyses.length
  const counts = analyses.reduce(
    (acc, item) => {
      const level = item.result?.risk_level || 'Low'
      acc[level] = (acc[level] || 0) + 1
      return acc
    },
    { Critical: 0, High: 0, Moderate: 0, Low: 0 }
  )

  return (
    <div className="dashboard-page">
      <div className="page-header">
        <div>
          <span className="section-tag">Session Workspace</span>
          <h1>ScamLens Dashboard</h1>
          <p className="muted">
            Real-time overview of analyses completed in your current browser session.
          </p>
        </div>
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

      {/* Session Metrics */}
      <div className="metrics-grid">
        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Total Session Analyses</span>
            <Activity size={18} className="cyan" />
          </div>
          <div className="metric-value">{total}</div>
          <span className="metric-sub">Recorded in current browser session</span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Critical / High Risk</span>
            <ShieldAlert size={18} className="danger-icon" />
          </div>
          <div className="metric-value">{counts.Critical + counts.High}</div>
          <span className="metric-sub">
            {counts.Critical} Critical • {counts.High} High
          </span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Moderate Risk</span>
            <Clock size={18} className="warn-icon" />
          </div>
          <div className="metric-value">{counts.Moderate}</div>
          <span className="metric-sub">Requires manual verification</span>
        </div>

        <div className="glass-card metric-card">
          <div className="metric-top">
            <span className="metric-label">Low Risk</span>
            <Sparkles size={18} className="blue" />
          </div>
          <div className="metric-value">{counts.Low}</div>
          <span className="metric-sub">No major indicators triggered</span>
        </div>
      </div>

      <div className="dashboard-grid">
        {/* Recent Analyses */}
        <section className="glass-card panel">
          <div className="panel-header">
            <h2>Recent Session Analyses</h2>
            <button
              type="button"
              className="btn btn-glass btn-sm"
              onClick={() => onNavigate('analyze')}
            >
              Quick Analyse
            </button>
          </div>

          {analyses.length === 0 ? (
            <div className="empty-state">
              <p>No analyses completed in this session yet.</p>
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
              {analyses.map((entry) => {
                const level = (entry.result?.risk_level || 'Low').toLowerCase()
                return (
                  <button
                    key={entry.id}
                    type="button"
                    className="history-item"
                    onClick={() => onViewAnalysis(entry)}
                  >
                    <div className="history-main">
                      <span className="history-snippet">{entry.textSnippet}</span>
                      <span className="history-meta">
                        {(entry.inputType || 'message').toUpperCase()} •{' '}
                        {entry.result?.approach?.channel || entry.channel} •{' '}
                        {entry.timestamp}
                      </span>
                    </div>
                    {entry.result?.risk_score !== null && entry.result?.risk_score !== undefined ? (
                      <span className={`risk-badge risk-${level}`}>
                        {entry.result.risk_score}/100 ({entry.result.risk_level})
                      </span>
                    ) : (
                      <span className="risk-badge">Scanned</span>
                    )}
                  </button>
                )
              })}
            </div>
          )}
        </section>

        {/* Sample Scenarios */}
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
