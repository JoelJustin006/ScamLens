import {
  ShieldAlert,
  Radar,
  BrainCircuit,
  MessageSquareWarning,
  Briefcase,
  Globe,
  Landmark,
  PhoneCall,
  Clock,
  ArrowRight,
  LayoutDashboard,
  CheckCircle2,
  Sparkles,
} from 'lucide-react'

const SCAM_CATEGORIES = [
  {
    icon: MessageSquareWarning,
    title: 'SMS and WhatsApp',
    desc: 'Phishing links, fake delivery alerts, and urgent account notices sent over messaging apps.',
  },
  {
    icon: Briefcase,
    title: 'Job and Investment',
    desc: 'Upfront registration fees, guaranteed crypto profits, and unrealistic daily-return promises.',
  },
  {
    icon: Globe,
    title: 'Fake Websites & Ads',
    desc: 'Sponsored ads and checkout links designed to capture card details or advance payments.',
  },
  {
    icon: Landmark,
    title: 'KYC and Banking',
    desc: 'Impersonated bank alerts demanding OTPs, PINs, passwords, or immediate KYC verification.',
  },
  {
    icon: PhoneCall,
    title: 'Fake Calls',
    desc: 'Transcripts impersonating police, customs, or support agents using arrest or penalty threats.',
  },
  {
    icon: Clock,
    title: 'Pressure & Urgency Tactics',
    desc: 'Artificial deadlines, secrecy demands, and emotional hooks that rush victims into acting.',
  },
]

const WORKFLOW_STEPS = [
  { step: '01', title: 'Submit Content', desc: 'Paste any suspicious message, email, or call transcript and select a channel.' },
  { step: '02', title: 'Detect Approach', desc: 'Identify the channel, claimed identity, impersonation target, and requested actions.' },
  { step: '03', title: 'Detect Hook', desc: 'Uncover psychological pressure, fear, urgency, secrecy, and financial manipulation.' },
  { step: '04', title: 'Calculate Risk', desc: 'Compute a transparent 0–100 heuristic risk score without double-counting.' },
  { step: '05', title: 'Show Recommendations', desc: 'Review matched evidence phrases and actionable steps to protect yourself.' },
]

export default function HomePage({ onNavigate, health }) {
  return (
    <div className="home-page">
      {/* Hero Section */}
      <section className="hero-section">
        <div className="hero-content">
          <div className="eyebrow">
            <Sparkles size={14} />
            <span>Two-Stage Scam Intelligence • Approach + Hook</span>
          </div>
          <h1>
            Detect AI-Powered Scams <span className="gradient-text">Before You Click</span>
          </h1>
          <p className="hero-subtitle">
            ScamLens dissects suspicious messages in two transparent stages: <strong>The Approach</strong> (how fraudsters reach and impersonate) and <strong>The Hook</strong> (how they manipulate urgency, fear, and trust).
          </p>
          <div className="hero-actions">
            <button
              type="button"
              className="btn btn-primary btn-lg"
              onClick={() => onNavigate('analyze')}
            >
              <span>Analyse a Scam</span>
              <ArrowRight size={18} />
            </button>
            <button
              type="button"
              className="btn btn-glass btn-lg"
              onClick={() => onNavigate('dashboard')}
            >
              <LayoutDashboard size={18} />
              <span>Explore Dashboard</span>
            </button>
          </div>
        </div>

        <div className="hero-visual glass-card">
          <div className="visual-header">
            <span className="visual-title">Live Detection Pipeline</span>
            <span className="status-chip">
              {health?.detection_engine?.status === 'ready' ? 'Engine Ready' : 'Heuristic Mode'}
            </span>
          </div>
          <div className="pipeline-preview">
            <div className="pipeline-stage">
              <div className="stage-icon blue">
                <Radar size={20} />
              </div>
              <div>
                <h3>Stage 1: Approach</h3>
                <p>Channel, claimed identity, impersonation target &amp; requested actions</p>
              </div>
            </div>
            <div className="pipeline-connector" />
            <div className="pipeline-stage">
              <div className="stage-icon cyan">
                <BrainCircuit size={20} />
              </div>
              <div>
                <h3>Stage 2: Hook</h3>
                <p>Urgency, fear threats, secrecy, advance-fee &amp; OTP pressure</p>
              </div>
            </div>
            <div className="pipeline-connector" />
            <div className="pipeline-stage">
              <div className="stage-icon emerald">
                <CheckCircle2 size={20} />
              </div>
              <div>
                <h3>Transparent 0–100 Risk Index</h3>
                <p>Explainable score breakdown &amp; protective recommendations</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Problem Section */}
      <section className="section">
        <div className="section-header">
          <span className="section-tag">The Threat</span>
          <h2>Why Modern Scams Are Harder to Spot</h2>
          <p>
            Fraudsters combine convincing impersonation with AI-polished phrasing to bypass basic spam filters and trigger fast emotional decisions.
          </p>
        </div>
        <div className="problem-grid">
          <div className="glass-card problem-card">
            <ShieldAlert className="card-icon blue" size={24} />
            <h3>1. Credible Impersonation</h3>
            <p>
              Attackers pose as banks, police, couriers, or recruiters—making a message look routine until you inspect what action it demands.
            </p>
          </div>
          <div className="glass-card problem-card">
            <BrainCircuit className="card-icon cyan" size={24} />
            <h3>2. Psychological Manipulation</h3>
            <p>
              Urgency deadlines, account suspension threats, secrecy demands, and guaranteed returns are engineered to stop you from verifying.
            </p>
          </div>
        </div>
      </section>

      {/* Features: Approach + Hook */}
      <section id="features" className="section">
        <div className="section-header">
          <span className="section-tag">Two-Stage Architecture</span>
          <h2>Approach + Hook Detection</h2>
          <p>
            Every analysis separates who the message claims to be from the psychological levers it pulls.
          </p>
        </div>

        <div className="two-col-grid">
          <div className="glass-card feature-card">
            <div className="feature-badge">Stage 1</div>
            <h3>The Approach</h3>
            <ul>
              <li>Identifies communication channel (SMS, WhatsApp, Email, Web, Social, Call)</li>
              <li>Separates claimed identity from verified sender</li>
              <li>Extracts impersonation target &amp; requested actions (OTP, PIN, link, fee)</li>
              <li>Prevents false alarms on benign bank or courier updates</li>
            </ul>
          </div>
          <div className="glass-card feature-card">
            <div className="feature-badge cyan">Stage 2</div>
            <h3>The Hook</h3>
            <ul>
              <li>Detects urgency, deadlines, and artificial time pressure</li>
              <li>Flags fear, arrest threats, and account suspension coercion</li>
              <li>Identifies secrecy/isolation and advance-fee or return claims</li>
              <li>Feeds a capped 0–100 score with per-factor explanations</li>
            </ul>
          </div>
        </div>

        <div className="categories-grid">
          {SCAM_CATEGORIES.map((cat) => {
            const Icon = cat.icon
            return (
              <div key={cat.title} className="glass-card category-card">
                <Icon className="card-icon cyan" size={22} />
                <h4>{cat.title}</h4>
                <p>{cat.desc}</p>
              </div>
            )
          })}
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="section">
        <div className="section-header">
          <span className="section-tag">Workflow</span>
          <h2>How ScamLens Works</h2>
          <p>Five transparent steps from raw message to actionable protection.</p>
        </div>
        <div className="steps-row">
          {WORKFLOW_STEPS.map((item) => (
            <div key={item.step} className="glass-card step-card">
              <span className="step-num">{item.step}</span>
              <h4>{item.title}</h4>
              <p>{item.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
      <footer className="footer">
        <div className="footer-inner">
          <div>
            <strong>ScamLens</strong> — Two-Stage Scam Detection &amp; Risk Intelligence
          </div>
          <p className="disclaimer-text">
            Disclaimer: ScamLens provides heuristic risk analysis and does not verify sender identity. A Low risk score does not guarantee a message is safe.
          </p>
        </div>
      </footer>
    </div>
  )
}
