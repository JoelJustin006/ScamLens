import { useEffect, useState } from 'react'
import Navbar from './components/Navbar'
import HomePage from './pages/HomePage'
import DashboardPage from './pages/DashboardPage'
import AnalysisPage from './pages/AnalysisPage'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export default function App() {
  const [activePage, setActivePage] = useState('home')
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
        if (active) {
          setHealth(null)
        }
      })
    return () => {
      active = false
    }
  }, [])

  const handleNavigate = (page) => {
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

  const handleAnalysisComplete = () => {
    // Results are persisted in SQLite by the backend endpoints.
  }

  const handleSelectSample = (sample) => {
    setSelectedResult(null)
    setDraft({ tab: 'message', text: sample.text, channel: sample.channel })
    handleNavigate('analyze')
  }

  const handleOpenHistoryRecord = async (recordId) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/history/${recordId}`)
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

  return (
    <div className="app-shell">
      <div className="bg-glow glow-1" aria-hidden="true" />
      <div className="bg-glow glow-2" aria-hidden="true" />

      <Navbar
        activePage={activePage}
        onNavigate={handleNavigate}
        onScrollSection={handleScrollSection}
        backendOnline={health?.status === 'ok'}
      />

      <main className="main-container">
        {activePage === 'home' && (
          <HomePage onNavigate={handleNavigate} health={health} />
        )}
        {activePage === 'dashboard' && (
          <DashboardPage
            health={health}
            onNavigate={handleNavigate}
            onSelectSample={handleSelectSample}
            onOpenHistoryRecord={handleOpenHistoryRecord}
          />
        )}
        {activePage === 'analyze' && (
          <AnalysisPage
            initialDraft={draft}
            initialResult={selectedResult}
            onAnalysisComplete={handleAnalysisComplete}
          />
        )}
      </main>
    </div>
  )
}
