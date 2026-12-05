import { Lock, LogIn, UserPlus, Search, X } from 'lucide-react'

export default function DashboardGateModal({
  onSignIn,
  onCreateAccount,
  onContinueAsGuest,
  onClose,
}) {
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="gate-modal-title">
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
          <span className="stage-icon blue">
            <Lock size={20} />
          </span>
          <div>
            <span className="section-tag">Registered Users Only</span>
            <h2 id="gate-modal-title">Unlock Your ScamLens Dashboard</h2>
          </div>
        </div>

        <p className="muted">
          Create a free account or sign in to access your personal analysis history, risk statistics and saved threat reports.
        </p>

        <div className="modal-actions">
          <button
            type="button"
            className="btn btn-primary btn-lg full-width"
            onClick={onSignIn}
          >
            <LogIn size={17} />
            <span>Sign In</span>
          </button>

          <button
            type="button"
            className="btn btn-glass btn-lg full-width"
            onClick={onCreateAccount}
          >
            <UserPlus size={17} />
            <span>Create Free Account</span>
          </button>

          <button
            type="button"
            className="btn btn-subtle full-width"
            onClick={onContinueAsGuest}
          >
            <Search size={16} />
            <span>Continue Checking as Guest</span>
          </button>
        </div>
      </div>
    </div>
  )
}
