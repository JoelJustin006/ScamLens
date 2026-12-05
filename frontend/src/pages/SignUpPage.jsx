import { useState } from 'react'
import { UserPlus, Eye, EyeOff, AlertTriangle, CheckCircle2, Loader2, ShieldCheck } from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function SignUpPage({ onSignUpSuccess, onNavigate }) {
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [successMsg, setSuccessMsg] = useState('')

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccessMsg('')

    if (fullName.trim().length < 2) {
      setError('Full name must be at least 2 characters.')
      return
    }
    if (!EMAIL_REGEX.test(email.trim())) {
      setError('Please enter a valid email address.')
      return
    }
    if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
      setError('Password must be at least 8 characters and include a letter and a number.')
      return
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }

    setLoading(true)
    try {
      const res = await fetch(`${API_BASE_URL}/api/auth/register`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          confirm_password: confirmPassword,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(data?.message || 'Unable to create account.')
      }
      setSuccessMsg('Account created! Redirecting to your dashboard...')
      setTimeout(() => onSignUpSuccess(data.user), 350)
    } catch (err) {
      setError(err.message || 'Unable to create account.')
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
            <span className="section-tag">Create Account</span>
            <h1>Sign Up for ScamLens</h1>
          </div>
        </div>
        <p className="muted">
          Create your private workspace to analyse scams and manage your own threat history.
        </p>

        <form className="auth-form" onSubmit={handleSubmit}>
          <div className="field-group">
            <label htmlFor="signup-name" className="field-label">Full Name</label>
            <input
              id="signup-name"
              type="text"
              className="text-input single-line"
              placeholder="Alex Morgan"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
            />
          </div>

          <div className="field-group">
            <label htmlFor="signup-email" className="field-label">Email Address</label>
            <input
              id="signup-email"
              type="email"
              className="text-input single-line"
              placeholder="you@example.com"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>

          <div className="field-group">
            <label htmlFor="signup-password" className="field-label">
              Password (min 8 chars, letters &amp; numbers)
            </label>
            <div className="password-wrap">
              <input
                id="signup-password"
                type={showPassword ? 'text' : 'password'}
                className="text-input single-line"
                placeholder="Create a strong password"
                autoComplete="new-password"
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

          <div className="field-group">
            <label htmlFor="signup-confirm" className="field-label">Confirm Password</label>
            <input
              id="signup-confirm"
              type={showPassword ? 'text' : 'password'}
              className="text-input single-line"
              placeholder="Re-enter your password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
            />
          </div>

          {error && (
            <div className="error-banner" role="alert">
              <AlertTriangle size={17} />
              <span>{error}</span>
            </div>
          )}

          {successMsg && (
            <div className="success-banner" role="status">
              <CheckCircle2 size={17} />
              <span>{successMsg}</span>
            </div>
          )}

          <button type="submit" className="btn btn-primary btn-lg full-width" disabled={loading}>
            {loading ? <Loader2 size={17} className="spin" /> : <UserPlus size={17} />}
            <span>{loading ? 'Creating Account...' : 'Create Account'}</span>
          </button>
        </form>

        <div className="auth-footer">
          <span className="muted-sm">Already have an account?</span>
          <button
            type="button"
            className="text-link"
            onClick={() => onNavigate('login')}
          >
            Sign In
          </button>
        </div>
      </div>
    </div>
  )
}
