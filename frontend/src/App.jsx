import { useEffect, useState } from 'react'
import Navbar from './components/Navbar'
import HomePage from './pages/HomePage'
import DashboardPage from './pages/DashboardPage'
import AnalysisPage from './pages/AnalysisPage'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const SESSION_KEY = 'scamlens_session_analyses'

function loadSessionAnalyses() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

export default function App() {
  const [activePage, setActivePage] = useState('home')
  const [health, setHealth] = useState(null)
  const [analyses, setAnalyses] = useState(loadSessionAnalyses)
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

  useEffect(() => {
    try {
      sessionStorage.setItem(SESSION_KEY, JSON.stringify(analyses))
    } catch {
      // Ignore storage quota errors
    }
  }, [analyses])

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

  const handleAnalysisComplete = ({ inputType = 'message', label, channel, result }) => {
    const rawLabel = label || ''
    const entry = {
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
      inputType,
      text: rawLabel,
      textSnippet: rawLabel.length > 90 ? `${rawLabel.slice(0, 90)}...` : rawLabel,
      channel,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      result,
    }
    setAnalyses((prev) => [entry, ...prev].slice(0, 25))
  }

  const handleSelectSample = (sample) => {
    setSelectedResult(null)
    setDraft({ tab: 'message', text: sample.text, channel: sample.channel })
    handleNavigate('analyze')
  }

  const handleViewAnalysis = (entry) => {
    setDraft({ tab: entry.inputType || 'message', text: entry.text, channel: entry.channel })
    setSelectedResult(entry.result)
    handleNavigate('analyze')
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
            analyses={analyses}
            onNavigate={handleNavigate}
            onSelectSample={handleSelectSample}
            onViewAnalysis={handleViewAnalysis}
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
