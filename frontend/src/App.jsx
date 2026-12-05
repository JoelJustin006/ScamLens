import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import Navbar from './components/Navbar'
import EntryChoiceModal from './components/EntryChoiceModal'
import DashboardGateModal from './components/DashboardGateModal'
import GuestLogoutModal from './components/GuestLogoutModal'
import HomePage from './pages/HomePage'
import DashboardPage from './pages/DashboardPage'
import AnalysisPage from './pages/AnalysisPage'
import LoginPage from './pages/LoginPage'
import SignUpPage from './pages/SignUpPage'
import AccountSettingsPage from './pages/AccountSettingsPage'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').trim().replace(/\/+$/, '')

const PATH_TO_PAGE = {
  '/': 'home',
  '/dashboard': 'dashboard',
  '/analysis': 'analyze',
  '/analyze': 'analyze',
  '/settings': 'settings',
  '/account-settings': 'settings',
  '/login': 'login',
  '/signup': 'signup',
}

const PAGE_TO_PATH = {
  home: '/',
  dashboard: '/dashboard',
  analyze: '/analysis',
  settings: '/settings',
  login: '/login',
  signup: '/signup',
}

function getInitialPageFromPath() {
  const normalized = (window.location.pathname || '/').toLowerCase().replace(/\/+$/, '') || '/'
  return PATH_TO_PAGE[normalized] || 'home'
}

export default function App() {
  const [activePage, setActivePage] = useState(getInitialPageFromPath)
  const [guestMode, setGuestMode] = useState(() => getInitialPageFromPath() === 'analyze')
  const [user, setUser] = useState(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [health, setHealth] = useState(null)
  const [healthStatus, setHealthStatus] = useState('checking')
  const [draft, setDraft] = useState(null)
  const [selectedResult, setSelectedResult] = useState(null)
  const [showEntryModal, setShowEntryModal] = useState(false)
  const [showDashboardGate, setShowDashboardGate] = useState(false)
  const [showGuestLogoutModal, setShowGuestLogoutModal] = useState(false)
  const [guestResetCounter, setGuestResetCounter] = useState(0)

  useEffect(() => {
    let active = true

    fetch(`${API_BASE_URL}/api/health`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (!active) return
        if (data) {
          setHealth(data)
          setHealthStatus(data.status === 'ok' ? 'online' : 'degraded')
        } else {
          setHealth(null)
          setHealthStatus('offline')
        }
      })
      .catch(() => {
        if (!active) return
        setHealth(null)
        setHealthStatus('offline')
      })

    fetch(`${API_BASE_URL}/api/auth/me`, { credentials: 'include' })
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active) {
          setUser(data?.user || null)
          setAuthChecked(true)
        }
      })
      .catch(() => {
        if (active) {
          setUser(null)
          setAuthChecked(true)
        }
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const targetPath = PAGE_TO_PATH[activePage] || '/'
    if (window.location.pathname !== targetPath) {
      window.history.pushState({ page: activePage }, '', targetPath)
    }
  }, [activePage])

  useEffect(() => {
    const onPopState = () => {
      const next = getInitialPageFromPath()
      if (next === 'analyze' && !user) {
        setGuestMode(true)
      }
      setActivePage(next)
    }
    window.addEventListener('popstate', onPopState)
    return () => window.removeEventListener('popstate', onPopState)
  }, [user])

  const handleNavigate = (page) => {
    if ((page === 'dashboard' || page === 'settings') && !user) {
      setShowDashboardGate(true)
      return
    }
    if (page === 'analyze' && !user && !guestMode) {
      setShowEntryModal(true)
      return
    }
    setActivePage(page)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleGetStarted = () => {
    if (user) {
      handleNavigate('analyze')
      return
    }
    setShowEntryModal(true)
  }

  const handleContinueAsGuest = () => {
    setShowEntryModal(false)
    setShowDashboardGate(false)
    setGuestMode(true)
    setActivePage('analyze')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleScrollSection = (sectionId) => {
    if (activePage !== 'home') {
      setActivePage('home')
      setTimeout(() => {
        document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' })
      }, 60)
    } else {
      document.getElementById(sectionId)?.scrollIntoView({ behavior: 'smooth' })
    }
  }

  const handleAuthSuccess = (authenticatedUser) => {
    setUser(authenticatedUser)
    setGuestMode(false)
    setShowEntryModal(false)
    setShowDashboardGate(false)
    setActivePage('dashboard')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleConfirmGuestLogout = () => {
    setShowGuestLogoutModal(false)
    setShowEntryModal(false)
    setShowDashboardGate(false)
    setGuestMode(false)
    setSelectedResult(null)
    setDraft(null)
    setGuestResetCounter((c) => c + 1)
    setActivePage('home')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleLogout = async () => {
    try {
      await fetch(`${API_BASE_URL}/api/auth/logout`, {
        method: 'POST',
        credentials: 'include',
      })
    } catch {
      // Clear local auth state even if network fails
    }
    setUser(null)
    setGuestMode(false)
    setSelectedResult(null)
    setDraft(null)
    setActivePage('home')
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleSelectSample = (sample) => {
    setSelectedResult(null)
    setDraft({ tab: 'message', text: sample.text, channel: sample.channel })
    handleNavigate('analyze')
  }

  const handleOpenHistoryRecord = async (recordId) => {
    if (!user) {
      setShowDashboardGate(true)
      return
    }
    try {
      const res = await fetch(`${API_BASE_URL}/api/history/${recordId}`, {
        credentials: 'include',
      })
      const data = await res.json().catch(() => null)
      if (!res.ok || !data?.item?.findings) {
        return
      }
      setDraft({ tab: data.item.analysis_type || 'message', text: '', channel: 'auto' })
      setSelectedResult(data.item.findings)
      handleNavigate('analyze')
    } catch {
      // Ignore transient navigation fetch errors
    }
  }

  const effectivePage =
    (activePage === 'dashboard' || activePage === 'settings') && authChecked && !user
      ? 'login'
      : activePage

  return (
    <div className="app-shell">
      <div className="bg-glow glow-1" aria-hidden="true" />
      <div className="bg-glow glow-2" aria-hidden="true" />

      <Navbar
        user={user}
        guestMode={guestMode}
        activePage={effectivePage}
        onNavigate={handleNavigate}
        onScrollSection={handleScrollSection}
        onGetStarted={handleGetStarted}
        onGuestLogout={() => setShowGuestLogoutModal(true)}
        onLogout={handleLogout}
        backendOnline={health?.status === 'ok'}
        healthStatus={healthStatus}
        health={health}
      />

      <main className="main-container">
        {!authChecked ? (
          <div className="empty-state" style={{ paddingTop: 80 }}>
            <Loader2 size={26} className="spin cyan" />
            <p>Checking session...</p>
          </div>
        ) : (
          <>
            {effectivePage === 'home' && (
              <HomePage
                onNavigate={handleNavigate}
                onGetStarted={handleGetStarted}
                health={health}
              />
            )}
            {effectivePage === 'login' && (
              <LoginPage
                onLoginSuccess={handleAuthSuccess}
                onNavigate={handleNavigate}
              />
            )}
            {effectivePage === 'signup' && (
              <SignUpPage
                onSignUpSuccess={handleAuthSuccess}
                onNavigate={handleNavigate}
              />
            )}
            {effectivePage === 'dashboard' && user && (
              <DashboardPage
                health={health}
                onNavigate={handleNavigate}
                onSelectSample={handleSelectSample}
                onOpenHistoryRecord={handleOpenHistoryRecord}
              />
            )}
            {effectivePage === 'analyze' && (user || guestMode) && (
              <AnalysisPage
                key={user ? user.id : `guest-${guestResetCounter}`}
                isGuest={!user}
                onRequestLogin={handleGetStarted}
                initialDraft={draft}
                initialResult={selectedResult}
                onAnalysisComplete={() => {}}
              />
            )}
            {effectivePage === 'settings' && user && (
              <AccountSettingsPage
                user={user}
                onUserUpdated={(updatedUser) => setUser(updatedUser)}
                onLoggedOutAll={() => {
                  setUser(null)
                  setSelectedResult(null)
                  setDraft(null)
                  setActivePage('login')
                }}
                onAccountDeleted={() => {
                  setUser(null)
                  setGuestMode(false)
                  setSelectedResult(null)
                  setDraft(null)
                  setActivePage('home')
                }}
                onSessionExpired={() => {
                  setUser(null)
                  setActivePage('login')
                }}
              />
            )}
          </>
        )}
      </main>

      {showEntryModal && (
        <EntryChoiceModal
          onContinueAsGuest={handleContinueAsGuest}
          onLogin={() => { setShowEntryModal(false); setActivePage('login') }}
          onSignUp={() => { setShowEntryModal(false); setActivePage('signup') }}
          onClose={() => setShowEntryModal(false)}
        />
      )}

      {showDashboardGate && (
        <DashboardGateModal
          onSignIn={() => { setShowDashboardGate(false); setActivePage('login') }}
          onCreateAccount={() => { setShowDashboardGate(false); setActivePage('signup') }}
          onContinueAsGuest={handleContinueAsGuest}
          onClose={() => setShowDashboardGate(false)}
        />
      )}

      {showGuestLogoutModal && (
        <GuestLogoutModal
          onConfirm={handleConfirmGuestLogout}
          onCancel={() => setShowGuestLogoutModal(false)}
        />
      )}
    </div>
  )
}
