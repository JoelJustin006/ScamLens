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
} from 'lucide-react'

export default function Navbar({
  user,
  activePage,
  onNavigate,
  onScrollSection,
  onLogout,
  backendOnline,
}) {
  const [menuOpen, setMenuOpen] = useState(false)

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

        {!user ? (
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
              <button
                type="button"
                className={`nav-link ${activePage === 'login' ? 'active' : ''}`}
                onClick={() => handleNav('login')}
              >
                <LogIn size={15} />
                <span>Login</span>
              </button>
              <button
                type="button"
                className={`nav-link ${activePage === 'signup' ? 'active' : ''}`}
                onClick={() => handleNav('signup')}
              >
                <span>Sign Up</span>
              </button>
            </nav>

            <div className="nav-actions">
              <span
                className={`api-dot ${backendOnline ? 'online' : 'offline'}`}
                title={backendOnline ? 'API Connected' : 'API Unreachable'}
              >
                <span className="dot" />
                {backendOnline ? 'API Ready' : 'API Offline'}
              </span>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => handleNav('login')}
              >
                <span>Get Started</span>
                <ArrowRight size={14} />
              </button>
            </div>
          </>
        ) : (
          <>
            <nav className="nav-links" aria-label="Authenticated Navigation">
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
              <span
                className={`api-dot ${backendOnline ? 'online' : 'offline'}`}
                title={backendOnline ? 'API Connected' : 'API Unreachable'}
              >
                <span className="dot" />
                {backendOnline ? 'API Ready' : 'API Offline'}
              </span>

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
