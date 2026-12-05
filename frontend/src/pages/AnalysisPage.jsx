import { useState, useEffect, useRef } from 'react'
import {
  Search,
  Trash2,
  AlertTriangle,
  Radar,
  BrainCircuit,
  Gauge,
  Loader2,
  Link2,
  QrCode,
  Phone,
  MessageSquare,
  Upload,
} from 'lucide-react'
import { CHANNEL_OPTIONS, SAMPLE_SCENARIOS } from '../data/samples'
import UnifiedThreatReport from '../components/UnifiedThreatReport'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

const TABS = [
  { id: 'message', label: 'Message Analyser', icon: MessageSquare },
  { id: 'url', label: 'URL Checker', icon: Link2 },
  { id: 'qr', label: 'QR / Image Scanner', icon: QrCode },
  { id: 'phone', label: 'Phone Checker', icon: Phone },
]

const COUNTRY_OPTIONS = [
  { code: 'IN', label: 'India (+91)' },
  { code: 'US', label: 'United States (+1)' },
  { code: 'GB', label: 'United Kingdom (+44)' },
  { code: 'AE', label: 'UAE (+971)' },
  { code: 'SG', label: 'Singapore (+65)' },
]

export default function AnalysisPage({
  isGuest = false,
  onRequestLogin,
  initialDraft,
  initialResult,
  onAnalysisComplete,
}) {
  const [activeTab, setActiveTab] = useState('message')

  // Message state
  const [text, setText] = useState(initialDraft?.text || '')
  const [channel, setChannel] = useState(initialDraft?.channel || 'auto')

  // URL state
  const [urlInput, setUrlInput] = useState('')

  // QR state
  const [qrFile, setQrFile] = useState(null)
  const [qrPreview, setQrPreview] = useState('')
  const [dragOver, setDragOver] = useState(false)
  const fileInputRef = useRef(null)

  // Phone state
  const [phoneInput, setPhoneInput] = useState('')
  const [country, setCountry] = useState('IN')

  // Shared request state
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(initialResult || null)

  useEffect(() => {
    if (initialDraft) {
      setActiveTab(initialDraft.tab || 'message')
      setText(initialDraft.text || '')
      setChannel(initialDraft.channel || 'auto')
    }
  }, [initialDraft])

  useEffect(() => {
    if (initialResult) {
      setActiveTab(initialResult.input_type || 'message')
      setResult(initialResult)
    }
  }, [initialResult])

  const switchTab = (tabId) => {
    setActiveTab(tabId)
    setError('')
    setResult(null)
  }

  const handleMessageAnalyze = async (e) => {
    e.preventDefault()
    setError('')
    if (!text.trim()) {
      setError('Please enter a message, email, or call transcript to analyse.')
      return
    }

    setLoading(true)
    try {
      const response = await fetch(`${API_BASE_URL}/api/analyze`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, channel }),
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(data?.message || `Request failed (${response.status})`)
      }
      setResult(data)
      onAnalysisComplete({ inputType: 'message', label: text, channel, result: data })
    } catch (err) {
      setError(err.message || 'Unable to reach the ScamLens backend API.')
    } finally {
      setLoading(false)
    }
  }

  const handleUrlCheck = async (e) => {
    e.preventDefault()
    setError('')
    if (!urlInput.trim()) {
      setError('Please enter a URL to analyse.')
      return
    }

    setLoading(true)
    try {
      const response = await fetch(`${API_BASE_URL}/api/check-url`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ url: urlInput }),
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(data?.message || `Request failed (${response.status})`)
      }
      setResult(data)
      onAnalysisComplete({ inputType: 'url', label: data.normalized_url || urlInput, channel: 'web', result: data })
    } catch (err) {
      setError(err.message || 'Unable to reach the ScamLens URL checker.')
    } finally {
      setLoading(false)
    }
  }

  const handleSelectQrFile = (file) => {
    if (!file) return
    setError('')
    setResult(null)
    setQrFile(file)
    const reader = new FileReader()
    reader.onload = () => setQrPreview(typeof reader.result === 'string' ? reader.result : '')
    reader.readAsDataURL(file)
  }

  const handleQrScan = async (e) => {
    e.preventDefault()
    setError('')
    if (!qrFile) {
      setError('Please upload a JPG, PNG, or WEBP image containing a QR code.')
      return
    }

    setLoading(true)
    try {
      const formData = new FormData()
      formData.append('image', qrFile)
      const response = await fetch(`${API_BASE_URL}/api/scan-image`, {
        method: 'POST',
        credentials: 'include',
        body: formData,
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(data?.message || `Scan failed (${response.status})`)
      }
      setResult(data)
      onAnalysisComplete({
        inputType: 'qr',
        label: data.decoded_content || qrFile.name,
        channel: 'qr',
        result: data,
      })
    } catch (err) {
      setError(err.message || 'Unable to scan image.')
    } finally {
      setLoading(false)
    }
  }

  const handlePhoneCheck = async (e) => {
    e.preventDefault()
    setError('')
    if (!phoneInput.trim()) {
      setError('Please enter a phone number to check.')
      return
    }

    setLoading(true)
    try {
      const response = await fetch(`${API_BASE_URL}/api/check-phone`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone: phoneInput, country }),
      })
      const data = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(data?.message || `Request failed (${response.status})`)
      }
      setResult(data)
      onAnalysisComplete({
        inputType: 'phone',
        label: data.normalized_number || phoneInput,
        channel: 'phone',
        result: data,
      })
    } catch (err) {
      setError(err.message || 'Unable to reach the ScamLens phone checker.')
    } finally {
      setLoading(false)
    }
  }

  const contributions = result?.score_breakdown?.contributions || []

  return (
    <div className="analysis-page">
      <div className="page-header">
        <div>
          <span className="section-tag">Multi-Input Threat Scanner</span>
          <h1>ScamLens Analyzer</h1>
          <p className="muted">
            Analyse suspicious messages, URLs, QR code images, and phone numbers using deterministic local checks.
          </p>
        </div>
        {isGuest && (
          <div className="guest-notice">
            <span className="guest-badge">Guest Mode</span>
            <span className="muted-sm">Results are not saved to history.</span>
            {onRequestLogin && (
              <button type="button" className="text-link" onClick={onRequestLogin}>
                Sign in to save
              </button>
            )}
          </div>
        )}
      </div>

      {/* Mode Tabs */}
      <div className="tabs-bar" role="tablist" aria-label="Analyzer Input Modes">
        {TABS.map((tab) => {
          const Icon = tab.icon
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={activeTab === tab.id}
              className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => switchTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
            </button>
          )
        })}
      </div>

      {/* TAB 1: MESSAGE ANALYSER */}
      {activeTab === 'message' && (
        <form className="glass-card analyzer-form" onSubmit={handleMessageAnalyze}>
          <div className="samples-bar">
            <span className="samples-label">Sample Messages:</span>
            <div className="samples-pills">
              {SAMPLE_SCENARIOS.map((sample) => (
                <button
                  key={sample.id}
                  type="button"
                  className="sample-pill"
                  onClick={() => {
                    setText(sample.text)
                    setChannel(sample.channel)
                    setError('')
                    setResult(null)
                  }}
                >
                  {sample.label}
                </button>
              ))}
            </div>
          </div>

          <label htmlFor="scam-input" className="field-label">
            Suspicious Message / Email / Transcript
          </label>
          <textarea
            id="scam-input"
            className="text-input"
            rows={5}
            maxLength={10000}
            placeholder="Paste an SMS, WhatsApp message, email, website offer, or phone-call transcript..."
            value={text}
            onChange={(e) => setText(e.target.value)}
          />

          <div className="form-controls">
            <div className="channel-select-wrap">
              <label htmlFor="channel-select" className="field-label-inline">
                Channel
              </label>
              <select
                id="channel-select"
                className="select-input"
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
              >
                {CHANNEL_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-buttons">
              <span className="char-count">{text.length} / 10,000</span>
              <button
                type="button"
                className="btn btn-glass"
                onClick={() => { setText(''); setChannel('auto'); setError(''); setResult(null) }}
                disabled={loading}
              >
                <Trash2 size={16} />
                <span>Clear</span>
              </button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? <Loader2 size={16} className="spin" /> : <Search size={16} />}
                <span>{loading ? 'Analysing...' : 'Analyse'}</span>
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={18} />
              <span>{error}</span>
            </div>
          )}
        </form>
      )}

      {/* TAB 2: URL CHECKER */}
      {activeTab === 'url' && (
        <form className="glass-card analyzer-form" onSubmit={handleUrlCheck}>
          <div className="samples-bar">
            <span className="samples-label">Sample URLs:</span>
            <div className="samples-pills">
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setUrlInput('https://paypa1-secure.xyz/login'); setError(''); setResult(null) }}
              >
                Lookalike Phishing URL
              </button>
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setUrlInput('https://bit.ly/hdfc-kyc-now'); setError(''); setResult(null) }}
              >
                Shortened KYC URL
              </button>
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setUrlInput('https://example.com'); setError(''); setResult(null) }}
              >
                Ordinary HTTPS URL
              </button>
            </div>
          </div>

          <label htmlFor="url-input" className="field-label">
            URL to Inspect (parsed locally — never fetched or opened)
          </label>
          <input
            id="url-input"
            type="text"
            className="text-input single-line"
            placeholder="https://example.com/verify"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
          />

          <div className="form-controls">
            <span className="muted-sm">Local structural inspection only</span>
            <div className="form-buttons">
              <button
                type="button"
                className="btn btn-glass"
                onClick={() => { setUrlInput(''); setError(''); setResult(null) }}
                disabled={loading}
              >
                <Trash2 size={16} />
                <span>Clear</span>
              </button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? <Loader2 size={16} className="spin" /> : <Link2 size={16} />}
                <span>{loading ? 'Checking...' : 'Analyse URL'}</span>
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={18} />
              <span>{error}</span>
            </div>
          )}
        </form>
      )}

      {/* TAB 3: QR / IMAGE SCANNER */}
      {activeTab === 'qr' && (
        <form className="glass-card analyzer-form" onSubmit={handleQrScan}>
          <label className="field-label">
            Upload QR Code Image (JPG, PNG, WEBP — max 5 MB)
          </label>
          <div
            className={`dropzone ${dragOver ? 'drag-over' : ''}`}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragOver(false)
              handleSelectQrFile(e.dataTransfer.files?.[0])
            }}
            onClick={() => fileInputRef.current?.click()}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') fileInputRef.current?.click() }}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
              hidden
              onChange={(e) => handleSelectQrFile(e.target.files?.[0])}
            />
            {qrPreview ? (
              <div className="qr-preview-wrap">
                <img src={qrPreview} alt="Uploaded QR preview" className="qr-preview-img" />
                <span className="muted-sm">{qrFile?.name}</span>
              </div>
            ) : (
              <div className="dropzone-empty">
                <Upload size={26} className="cyan" />
                <span>Drag &amp; drop a QR image here, or click to browse</span>
                <span className="muted-sm">Scanned in memory; never saved permanently</span>
              </div>
            )}
          </div>

          <div className="form-controls">
            <span className="muted-sm">Decoded URLs are checked automatically</span>
            <div className="form-buttons">
              <button
                type="button"
                className="btn btn-glass"
                onClick={() => { setQrFile(null); setQrPreview(''); setError(''); setResult(null) }}
                disabled={loading}
              >
                <Trash2 size={16} />
                <span>Clear</span>
              </button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? <Loader2 size={16} className="spin" /> : <QrCode size={16} />}
                <span>{loading ? 'Scanning...' : 'Scan QR'}</span>
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={18} />
              <span>{error}</span>
            </div>
          )}
        </form>
      )}

      {/* TAB 4: PHONE NUMBER CHECKER */}
      {activeTab === 'phone' && (
        <form className="glass-card analyzer-form" onSubmit={handlePhoneCheck}>
          <div className="samples-bar">
            <span className="samples-label">Sample Numbers:</span>
            <div className="samples-pills">
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setPhoneInput('+919876543210'); setCountry('IN'); setError(''); setResult(null) }}
              >
                Valid Indian Mobile
              </button>
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setPhoneInput('+919999999999'); setCountry('IN'); setError(''); setResult(null) }}
              >
                Repeated Digits
              </button>
              <button
                type="button"
                className="sample-pill"
                onClick={() => { setPhoneInput('+9198765'); setCountry('IN'); setError(''); setResult(null) }}
              >
                Malformed Length
              </button>
            </div>
          </div>

          <div className="phone-inputs-row">
            <div className="phone-field">
              <label htmlFor="phone-input" className="field-label">Phone Number</label>
              <input
                id="phone-input"
                type="text"
                className="text-input single-line"
                placeholder="+919876543210"
                value={phoneInput}
                onChange={(e) => setPhoneInput(e.target.value)}
              />
            </div>

            <div className="country-field">
              <label htmlFor="country-select" className="field-label">Expected Country</label>
              <select
                id="country-select"
                className="select-input"
                value={country}
                onChange={(e) => setCountry(e.target.value)}
              >
                {COUNTRY_OPTIONS.map((c) => (
                  <option key={c.code} value={c.code}>{c.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-controls">
            <span className="muted-sm">Format &amp; numbering metadata check only</span>
            <div className="form-buttons">
              <button
                type="button"
                className="btn btn-glass"
                onClick={() => { setPhoneInput(''); setCountry('IN'); setError(''); setResult(null) }}
                disabled={loading}
              >
                <Trash2 size={16} />
                <span>Clear</span>
              </button>
              <button type="submit" className="btn btn-primary" disabled={loading}>
                {loading ? <Loader2 size={16} className="spin" /> : <Phone size={16} />}
                <span>{loading ? 'Checking...' : 'Analyse Number'}</span>
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={18} />
              <span>{error}</span>
            </div>
          )}
        </form>
      )}

      {/* UNIFIED RESULTS */}
      {result && result.input_type === 'message' && (
        <UnifiedThreatReport
          sourceType="message"
          riskScore={result.risk_score}
          riskLevel={result.risk_level}
          explanation={result.explanation}
          llmSummary={result.llm_explanation}
          evidence={result.evidence || []}
          recommendations={result.recommendations || []}
          disclaimer={result.disclaimer}
        >
          <div className="results-grid">
            <section className="glass-card result-card">
              <div className="result-card-header">
                <Radar size={18} className="blue" />
                <h2>Stage 1: Approach Analysis</h2>
              </div>
              <dl className="kv-list">
                <div><dt>Channel</dt><dd>{result.approach?.channel || 'Other/unknown'}</dd></div>
                <div><dt>Claimed Identity</dt><dd>{result.approach?.claimed_identity || 'Other/unknown'}</dd></div>
                <div><dt>Impersonation Target</dt><dd>{result.approach?.impersonation_target || 'None specified'}</dd></div>
                <div>
                  <dt>Scam Categories</dt>
                  <dd className="tag-list">
                    {(result.approach?.scam_categories || []).map((cat) => (
                      <span key={cat} className="tag">{cat}</span>
                    ))}
                  </dd>
                </div>
                <div>
                  <dt>Requested Actions</dt>
                  <dd className="tag-list">
                    {result.approach?.requested_actions?.length ? (
                      result.approach.requested_actions.map((act) => (
                        <span key={act} className="tag tag-warn">{act}</span>
                      ))
                    ) : (
                      <span className="muted-sm">None detected</span>
                    )}
                  </dd>
                </div>
              </dl>
            </section>

            <section className="glass-card result-card">
              <div className="result-card-header">
                <BrainCircuit size={18} className="cyan" />
                <h2>Stage 2: Hook Detection</h2>
              </div>
              {result.hooks?.length ? (
                <div className="hooks-list">
                  {result.hooks.map((hook) => (
                    <div key={hook.name} className="hook-item">
                      <div className="hook-top">
                        <strong>{hook.name}</strong>
                        <span className={`sev-pill sev-${hook.severity || 'medium'}`}>{hook.severity}</span>
                      </div>
                      <p>{hook.explanation}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="muted">No psychological pressure hooks detected.</p>
              )}
            </section>
          </div>

          <section className="glass-card result-card">
            <div className="result-card-header">
              <Gauge size={18} className="blue" />
              <h2>Score Breakdown</h2>
            </div>
            {contributions.length ? (
              <ul className="breakdown-list">
                {contributions.map((item) => (
                  <li key={item.factor}>
                    <div><strong>{item.factor}</strong><span>{item.reason}</span></div>
                    <span className="points">+{item.points}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="muted">0 points — no heuristic risk factors triggered.</p>
            )}
          </section>
        </UnifiedThreatReport>
      )}

      {result && result.input_type === 'url' && (
        <UnifiedThreatReport
          sourceType="url"
          riskScore={result.risk_score}
          riskLevel={result.risk_level}
          explanation={result.explanation}
          evidence={result.evidence || []}
          recommendations={result.recommendations || []}
          limitations={result.limitations || []}
        >
          <div className="results-grid">
            <section className="glass-card result-card">
              <div className="result-card-header">
                <Link2 size={18} className="blue" />
                <h2>Domain &amp; URL Details</h2>
              </div>
              <dl className="kv-list">
                <div><dt>Normalised URL</dt><dd><code>{result.normalized_url}</code></dd></div>
                <div><dt>Hostname</dt><dd>{result.hostname}</dd></div>
                <div><dt>Scheme / Port</dt><dd>{result.domain_info?.scheme?.toUpperCase()} {result.domain_info?.port ? `(port ${result.domain_info.port})` : ''}</dd></div>
                <div><dt>Subdomains</dt><dd>{result.domain_info?.subdomain_count ?? 0}</dd></div>
              </dl>
            </section>

            <section className="glass-card result-card">
              <div className="result-card-header">
                <Gauge size={18} className="cyan" />
                <h2>Detected URL Indicators</h2>
              </div>
              {result.indicators?.length ? (
                <div className="hooks-list">
                  {result.indicators.map((ind) => (
                    <div key={ind.name} className="hook-item">
                      <div className="hook-top">
                        <strong>{ind.name}</strong>
                        <span className="points">+{ind.points}</span>
                      </div>
                      <p>{ind.reason}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="muted">No structural URL indicators flagged.</p>
              )}
            </section>
          </div>
        </UnifiedThreatReport>
      )}

      {result && result.input_type === 'qr' && (
        <UnifiedThreatReport
          sourceType="qr"
          riskScore={result.risk_score}
          riskLevel={result.risk_level}
          explanation={
            result.qr_detected
              ? `QR code decoded (${result.content_type}).`
              : 'No QR code was detected in the uploaded image.'
          }
          evidence={result.url_analysis?.evidence || []}
          recommendations={result.recommendations || []}
          limitations={result.limitations || []}
        >
          <section className="glass-card result-card">
            <div className="result-card-header">
              <QrCode size={18} className="cyan" />
              <h2>Decoded QR Payload</h2>
            </div>
            {result.qr_detected ? (
              <dl className="kv-list">
                <div><dt>Content Type</dt><dd>{result.content_type}</dd></div>
                <div><dt>Decoded Content</dt><dd><code>{result.decoded_content}</code></dd></div>
                {result.url_analysis && (
                  <div>
                    <dt>Embedded URL Indicators</dt>
                    <dd className="tag-list">
                      {result.url_analysis.indicators?.length ? (
                        result.url_analysis.indicators.map((i) => (
                          <span key={i.name} className="tag tag-warn">{i.name} (+{i.points})</span>
                        ))
                      ) : (
                        <span className="muted-sm">No URL red flags</span>
                      )}
                    </dd>
                  </div>
                )}
              </dl>
            ) : (
              <p className="muted">No QR code found in this {result.image_info?.format} image.</p>
            )}
          </section>
        </UnifiedThreatReport>
      )}

      {result && result.input_type === 'phone' && (
        <UnifiedThreatReport
          sourceType="phone"
          riskScore={result.risk_score}
          riskLevel={result.risk_level}
          explanation={result.explanation}
          evidence={result.evidence || []}
          recommendations={result.recommendations || []}
          limitations={result.limitations || []}
        >
          <div className="results-grid">
            <section className="glass-card result-card">
              <div className="result-card-header">
                <Phone size={18} className="blue" />
                <h2>Number Format Validation</h2>
              </div>
              <dl className="kv-list">
                <div><dt>Normalised Number</dt><dd><code>{result.normalized_number}</code></dd></div>
                <div><dt>Selected / Detected Region</dt><dd>{result.country} / {result.detected_region || 'Unknown'}</dd></div>
                <div><dt>Valid Format</dt><dd>{result.format_validation?.is_valid ? 'Yes' : 'No'}</dd></div>
                <div><dt>Number Type</dt><dd>{result.format_validation?.number_type || 'unknown'}</dd></div>
              </dl>
            </section>

            <section className="glass-card result-card">
              <div className="result-card-header">
                <Gauge size={18} className="cyan" />
                <h2>Format &amp; Metadata Indicators</h2>
              </div>
              {result.indicators?.length ? (
                <div className="hooks-list">
                  {result.indicators.map((ind) => (
                    <div key={ind.name} className="hook-item">
                      <div className="hook-top">
                        <strong>{ind.name}</strong>
                        <span className="points">+{ind.points}</span>
                      </div>
                      <p>{ind.reason}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="muted">No formatting or metadata anomalies detected.</p>
              )}
            </section>
          </div>
        </UnifiedThreatReport>
      )}
    </div>
  )
}
