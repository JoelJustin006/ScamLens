import { ShieldCheck, Search, LogIn, UserPlus, X } from 'lucide-react'

export default function EntryChoiceModal({
  onContinueAsGuest,
  onLogin,
  onSignUp,
  onClose,
}) {
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="entry-modal-title">
      <div className="glass-card modal-card">
        <button
          type="button"
          className="modal-close"
          aria-label="Close"
          onClick={onClose}
        >
          <X size={18} />
        </button>

        <div className="modal-header">
          <span className="brand-icon">
            <ShieldCheck size={20} />
          </span>
          <div>
            <span className="section-tag">Choose Your Experience</span>
            <h2 id="entry-modal-title">Get Started with ScamLens</h2>
          </div>
        </div>

        <p className="muted">
          Check suspicious messages, URLs, QR codes, and phone numbers immediately as a guest, or sign in to save your personal threat history.
        </p>

        <div className="entry-options">
          <button
            type="button"
            className="entry-option-card primary"
            onClick={onContinueAsGuest}
          >
            <Search size={20} className="cyan" />
            <div>
              <strong>Continue as Guest</strong>
              <span>Use all four fraud-checking tools immediately without registration.</span>
            </div>
          </button>

          <button
            type="button"
            className="entry-option-card"
            onClick={onLogin}
          >
            <LogIn size={20} className="blue" />
            <div>
              <strong>Login / Sign In</strong>
              <span>Access your registered dashboard, risk stats, and saved reports.</span>
            </div>
          </button>
        </div>

        <div className="auth-footer">
          <span className="muted-sm">Need a free account?</span>
          <button type="button" className="text-link" onClick={onSignUp}>
            <UserPlus size={13} style={{ display: 'inline', marginRight: 4 }} />
            Create Free Account
          </button>
        </div>
      </div>
    </div>
  )
}
