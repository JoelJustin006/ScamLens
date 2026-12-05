import { ShieldCheck, LayoutDashboard, Search, ArrowRight } from 'lucide-react'

export default function Navbar({ activePage, onNavigate, onScrollSection, backendOnline }) {
  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button
          type="button"
          className="brand"
          onClick={() => onNavigate('home')}
        >
          <span className="brand-icon">
            <ShieldCheck size={20} />
          </span>
          <span className="brand-name">ScamLens</span>
        </button>

        <nav className="nav-links" aria-label="Main Navigation">
          <button
            type="button"
            className={`nav-link ${activePage === 'home' ? 'active' : ''}`}
            onClick={() => onNavigate('home')}
          >
            Home
          </button>
          <button
            type="button"
            className="nav-link"
            onClick={() => onScrollSection('features')}
          >
            Features
          </button>
          <button
            type="button"
            className="nav-link"
            onClick={() => onScrollSection('how-it-works')}
          >
            How It Works
          </button>
          <button
            type="button"
            className={`nav-link ${activePage === 'dashboard' ? 'active' : ''}`}
            onClick={() => onNavigate('dashboard')}
          >
            <LayoutDashboard size={15} />
            <span>Dashboard</span>
          </button>
        </nav>

        <div className="nav-actions">
          <span className={`api-dot ${backendOnline ? 'online' : 'offline'}`} title={backendOnline ? 'API Connected' : 'API Unreachable'}>
            <span className="dot" />
            {backendOnline ? 'API Ready' : 'API Offline'}
          </span>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => onNavigate('analyze')}
          >
            <Search size={15} />
            <span>Get Started</span>
            <ArrowRight size={14} />
          </button>
        </div>
      </div>
    </header>
  )
}
