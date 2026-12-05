import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import Navbar from './components/Navbar'
import HomePage from './pages/HomePage'
import DashboardPage from './pages/DashboardPage'
import AnalysisPage from './pages/AnalysisPage'
import LoginPage from './pages/LoginPage'
import SignUpPage from './pages/SignUpPage'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const PROTECTED_PAGES = new Set(['dashboard', 'analyze'])

export default function App() {
  const [activePage, setActivePage] = useState('home')
  const [postLoginTarget, setPostLoginTarget] = useState('dashboard')
  const [user, setUser] = useState(null)
  const [authChecked, setAuthChecked] = useState(false)
  const [health, setHealth] = useState(null)
  const [draft, setDraft] = useState(null)
  const [selectedResult, setSelectedResult] = useState(null)

  useEffect(() => {
    let active = true

    fetch(`${API_BASE_URL}/api/health`)
      .then((res) => (res.ok ? res.json() : null))
      .then((data) => {
        if (active && data) {
          setHealth(data)
        }
      })
      .catch(() => {
        if (active) setHealth(null)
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

  const handleNavigate = (page) => {
    if (PROTECTED_PAGES.has(page) && !user) {
      setPostLoginTarget(page)
      setActivePage('login')
      window.scrollTo({ top: 0, behavior: 'smooth' })
      return
    }
    setActivePage(page)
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
    const target = PROTECTED_PAGES.has(postLoginTarget) ? postLoginTarget : 'dashboard'
    setPostLoginTarget('dashboard')
    setActivePage(target)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const handleLogout = async () => {
    try {
      await fetch(`${API_BASE_URL}/api/auth/logout`, {
        method: 'POST',
        credentials: 'include',
      })
    } catch {
      // Clear local auth state even if network request fails
    }
    setUser(null)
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
      handleNavigate('login')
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
    PROTECTED_PAGES.has(activePage) && !user ? 'login' : activePage

  return (
    <div className="app-shell">
      <div className="bg-glow glow-1" aria-hidden="true" />
      <div className="bg-glow glow-2" aria-hidden="true" />

      <Navbar
        user={user}
        activePage={effectivePage}
        onNavigate={handleNavigate}
        onScrollSection={handleScrollSection}
        onLogout={handleLogout}
        backendOnline={health?.status === 'ok'}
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
              <HomePage onNavigate={handleNavigate} health={health} />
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
            {effectivePage === 'analyze' && user && (
              <AnalysisPage
                initialDraft={draft}
                initialResult={selectedResult}
                onAnalysisComplete={() => {}}
              />
            )}
          </>
        )}
      </main>
    </div>
  )
}
