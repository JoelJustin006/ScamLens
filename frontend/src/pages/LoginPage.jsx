import { useState } from 'react'
import { LogIn, Eye, EyeOff, AlertTriangle, Loader2, ShieldCheck } from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

export default function LoginPage({ onLoginSuccess, onNavigate }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (!email.trim() || !password) {
      setError('Please enter both your email address and password.')
      return
    }

    setLoading(true)
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/login`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email.trim(), password }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.message || 'Unable to sign in. Please check your credentials.')
      }
      onLoginSuccess(data.user)
    } catch (err) {
      setError(err.message || 'Unable to sign in.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-page">
      <div className="glass-card auth-card">
        <div className="auth-header">
          <span className="brand-icon">
            <ShieldCheck size={20} />
          </span>
          <div>
            <span className="section-tag">Protected Access</span>
            <h1>Sign In to ScamLens</h1>
          </div>
        </div>
        <p className="muted">
          Access your protected threat dashboard, multi-input scanners, and private analysis history.
        </p>

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="field-group">
            <label htmlFor="login-email" className="field-label">Email Address</label>
            <input
              id="login-email"
              type="email"
              className="text-input single-line"
              placeholder="you@example.com"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field-group">
            <label htmlFor="login-password" className="field-label">Password</label>
            <div className="password-wrap">
              <input
                id="login-password"
                type={showPassword ? 'text' : 'password'}
                className="text-input single-line"
                placeholder="Enter your password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              <button
                type="button"
                className="pw-toggle"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                onClick={() => setShowPassword((v) => !v)}
              >
                {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={17} />
              <span>{error}</span>
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg full-width" disabled={loading}>
            {loading ? <Loader2 size={17} className="spin" /> : <LogIn size={17} />}
            <span>{loading ? 'Signing In...' : 'Sign In'}</span>
          </button>
        </form>

        <div className="auth-footer">
          <span className="muted-sm">New to ScamLens?</span>
          <button
            type="button"
            className="text-link"
            onClick={() => onNavigate('signup')}
          >
            Create an account
          </button>
        </div>
      </div>
    </div>
  )
}
