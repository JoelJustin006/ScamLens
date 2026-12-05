import {
  Gauge,
  ListChecks,
  ShieldCheck,
  AlertCircle,
  Sparkles,
  Download,
} from 'lucide-react'

const SOURCE_LABELS = {
  message: 'Message Analysis',
  url: 'URL Analysis',
  qr: 'QR / Image Scan',
  phone: 'Phone Number Check',
}

export default function UnifiedThreatReport({
  sourceType,
  riskScore,
  riskLevel,
  explanation,
  llmSummary,
  evidence = [],
  recommendations = [],
  limitations = [],
  disclaimer,
  children,
}) {
  const levelClass = riskLevel ? `risk-${riskLevel.toLowerCase()}` : ''

  const handleExportJson = () => {
    const sanitizedReport = {
      report_version: '1.0',
      exported_at: new Date().toISOString(),
      analysis_type: sourceType,
      risk_score: riskScore ?? null,
      risk_level: riskLevel ?? null,
      explanation: explanation || '',
      evidence,
      recommendations,
      limitations,
      disclaimer:
        disclaimer ||
        'ScamLens provides heuristic risk analysis only and does not verify sender or caller identity.',
    }

    const blob = new Blob([JSON.stringify(sanitizedReport, null, 2)], {
      type: 'application/json',
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `scamlens-${sourceType || 'threat'}-report.json`
    document.body.appendChild(link)
    link.click()
    link.remove()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="results-section">
      {/* Unified Risk Banner */}
      <div className="glass-card risk-banner">
        <div className="risk-score-box">
          <Gauge size={24} className="cyan" />
          <div>
            <span className="muted-sm">
              {SOURCE_LABELS[sourceType] || 'Threat Report'} • Risk Score
            </span>
            <div className="score-display">
              <strong>{riskScore !== null && riskScore !== undefined ? riskScore : 'N/A'}</strong>
              {riskScore !== null && riskScore !== undefined && <span>/ 100</span>}
            </div>
          </div>
        </div>

        <div className="risk-summary">
          <div className="badge-row">
            <span className="source-pill">{SOURCE_LABELS[sourceType] || sourceType}</span>
            {riskLevel ? (
              <span className={`risk-badge lg ${levelClass}`}>{riskLevel} Risk</span>
            ) : (
              <span className="risk-badge lg">No Score Applicable</span>
            )}
          </div>
          <p>{explanation}</p>
        </div>

        <button
          type="button"
          className="btn btn-glass btn-sm"
          onClick={handleExportJson}
          title="Export sanitised JSON report"
        >
          <Download size={15} />
          <span>Export JSON</span>
        </button>
      </div>

      {/* Optional LLM Summary */}
      {llmSummary?.used && llmSummary?.summary && (
        <section className="glass-card result-card llm-card">
          <div className="result-card-header">
            <Sparkles size={18} className="cyan" />
            <h2>AI Summary ({llmSummary.provider})</h2>
          </div>
          <p className="muted">{llmSummary.summary}</p>
        </section>
      )}

      {/* Mode-specific details */}
      {children}

      {/* Evidence */}
      {evidence.length > 0 && (
        <section className="glass-card result-card">
          <div className="result-card-header">
            <ListChecks size={18} className="cyan" />
            <h2>Matched Evidence</h2>
          </div>
          <div className="tag-list">
            {evidence.map((phrase) => (
              <code key={phrase} className="evidence-chip">
                {phrase}
              </code>
            ))}
          </div>
        </section>
      )}

      {/* Recommendations & Limitations */}
      <section className="glass-card result-card">
        <div className="result-card-header">
          <ShieldCheck size={18} className="emerald" />
          <h2>Protective Recommendations</h2>
        </div>
        {recommendations.length > 0 && (
          <ul className="rec-list">
            {recommendations.map((rec) => (
              <li key={rec}>{rec}</li>
            ))}
          </ul>
        )}

        {limitations.length > 0 && (
          <div className="limitations-box">
            <div className="limitations-title">
              <AlertCircle size={15} />
              <span>Verification Limitations</span>
            </div>
            <ul>
              {limitations.map((lim) => (
                <li key={lim}>{lim}</li>
              ))}
            </ul>
          </div>
        )}

        {disclaimer && <p className="disclaimer-box">{disclaimer}</p>}
      </section>
    </div>
  )
}
