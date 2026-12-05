import { useState } from 'react'
import {
  ShieldCheck,
  LayoutDashboard,
  Search,
  ArrowRight,
  LogIn,
  LogOut,
  User,
  ChevronDown,
  Lock,
  Settings,
} from 'lucide-react'

export default function Navbar({
  user,
  guestMode,
  activePage,
  onNavigate,
  onScrollSection,
  onGetStarted,
  onGuestLogout,
  onLogout,
  backendOnline,
  healthStatus,
  health,
}) {
  const [menuOpen, setMenuOpen] = useState(false)

  const resolvedStatus = healthStatus || (backendOnline ? 'online' : 'offline')
  const dbInfo = health?.persistence
  const dbLabel = dbInfo
    ? `${dbInfo.backend || 'database'} ${dbInfo.connected ? 'connected' : 'disconnected'}`
    : ''

  const apiBadgeLabel =
    resolvedStatus === 'checking'
      ? 'Checking...'
      : resolvedStatus === 'online'
        ? 'API Online'
        : resolvedStatus === 'degraded'
          ? 'API Degraded'
          : 'API Offline'

  const apiBadgeTitle =
    resolvedStatus === 'checking'
      ? 'Checking backend API and database connectivity...'
      : resolvedStatus === 'online'
        ? `API Connected${dbLabel ? ` (${dbLabel})` : ''}`
        : resolvedStatus === 'degraded'
          ? `API Reachable, Database Issue${dbLabel ? ` (${dbLabel})` : ''}`
          : 'API Unreachable'

  const apiStatusIndicator = (
    <span className={`api-dot ${resolvedStatus}`} title={apiBadgeTitle}>
      <span className="dot" />
      {apiBadgeLabel}
    </span>
  )

  const handleNav = (page) => {
    setMenuOpen(false)
    onNavigate(page)
  }

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button
          type="button"
          className="brand"
          onClick={() => handleNav('home')}
        >
          <span className="brand-icon">
            <ShieldCheck size={20} />
          </span>
          <span className="brand-name">ScamLens</span>
        </button>

        {!user && !guestMode && (
          <>
            <nav className="nav-links" aria-label="Public Navigation">
              <button
                type="button"
                className={`nav-link ${activePage === 'home' ? 'active' : ''}`}
                onClick={() => handleNav('home')}
              >
                Home
              </button>
              <button
                type="button"
                className="nav-link"
                onClick={() => { setMenuOpen(false); onScrollSection('features') }}
              >
                Features
              </button>
              <button
                type="button"
                className="nav-link"
                onClick={() => { setMenuOpen(false); onScrollSection('how-it-works') }}
              >
                How It Works
              </button>
            </nav>

            <div className="nav-actions">
              {apiStatusIndicator}
              <button
                type="button"
                className="btn btn-glass btn-sm"
                onClick={onGetStarted}
              >
                <LogIn size={14} />
                <span>Login</span>
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={onGetStarted}
              >
                <span>Get Started</span>
                <ArrowRight size={14} />
              </button>
            </div>
          </>
        )}

        {!user && guestMode && (
          <>
            <nav className="nav-links" aria-label="Guest Navigation">
              <button
                type="button"
                className={`nav-link ${activePage === 'home' ? 'active' : ''}`}
                onClick={() => handleNav('home')}
              >
                Home
              </button>
              <button
                type="button"
                className={`nav-link ${activePage === 'analyze' ? 'active' : ''}`}
                onClick={() => handleNav('analyze')}
              >
                <Search size={15} />
                <span>Analysis</span>
              </button>
              <button
                type="button"
                className="nav-link"
                onClick={() => handleNav('dashboard')}
              >
                <Lock size={14} className="muted-icon" />
                <span>Dashboard</span>
              </button>
            </nav>

            <div className="nav-actions">
              <span className="guest-badge">Guest Mode</span>
              <button
                type="button"
                className="btn btn-glass btn-sm"
                onClick={onGuestLogout}
              >
                <LogOut size={14} />
                <span>Logout</span>
              </button>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={onGetStarted}
              >
                <LogIn size={14} />
                <span>Sign In</span>
              </button>
            </div>
          </>
        )}

        {user && (
          <>
            <nav className="nav-links" aria-label="Registered Navigation">
              <button
                type="button"
                className={`nav-link ${activePage === 'home' ? 'active' : ''}`}
                onClick={() => handleNav('home')}
              >
                Home
              </button>
              <button
                type="button"
                className={`nav-link ${activePage === 'dashboard' ? 'active' : ''}`}
                onClick={() => handleNav('dashboard')}
              >
                <LayoutDashboard size={15} />
                <span>Dashboard</span>
              </button>
              <button
                type="button"
                className={`nav-link ${activePage === 'analyze' ? 'active' : ''}`}
                onClick={() => handleNav('analyze')}
              >
                <Search size={15} />
                <span>Analysis</span>
              </button>
            </nav>

            <div className="nav-actions">
              {apiStatusIndicator}

              <div className="user-menu-wrap">
                <button
                  type="button"
                  className="user-menu-btn"
                  onClick={() => setMenuOpen((o) => !o)}
                  aria-expanded={menuOpen}
                >
                  <User size={15} className="cyan" />
                  <span className="user-menu-name">{user.full_name}</span>
                  <ChevronDown size={14} />
                </button>

                {menuOpen && (
                  <div className="user-dropdown glass-card">
                    <div className="user-dropdown-meta">
                      <strong>{user.full_name}</strong>
                      <span>{user.email}</span>
                    </div>
                    <button
                      type="button"
                      className="dropdown-item"
                      onClick={() => handleNav('dashboard')}
                    >
                      <LayoutDashboard size={15} />
                      <span>Dashboard</span>
                    </button>
                    <button
                      type="button"
                      className="dropdown-item"
                      onClick={() => handleNav('analyze')}
                    >
                      <Search size={15} />
                      <span>Analysis</span>
                    </button>
                    <button
                      type="button"
                      className="dropdown-item"
                      onClick={() => handleNav('settings')}
                    >
                      <Settings size={15} />
                      <span>Account Settings</span>
                    </button>
                    <div className="dropdown-divider" role="separator" />
                    <button
                      type="button"
                      className="dropdown-item danger"
                      onClick={() => { setMenuOpen(false); onLogout() }}
                    >
                      <LogOut size={15} />
                      <span>Logout</span>
                    </button>
                  </div>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </header>
  )
}
