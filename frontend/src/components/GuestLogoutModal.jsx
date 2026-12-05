import { LogOut, X } from 'lucide-react'

export default function GuestLogoutModal({ onConfirm, onCancel }) {
  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="guest-logout-title"
    >
      <div className="glass-card modal-card">
        <button
          type="button"
          className="modal-close"
          aria-label="Cancel"
          onClick={onCancel}
        >
          <X size={18} />
        </button>

        <div className="modal-header">
          <span className="stage-icon blue">
            <LogOut size={20} />
          </span>
          <div>
            <span className="section-tag">Guest Session</span>
            <h2 id="guest-logout-title">Exit Guest Mode?</h2>
          </div>
        </div>

        <p className="muted">
          Your temporary analysis results and unsaved session data will be cleared.
        </p>

        <div className="modal-actions-row">
          <button
            type="button"
            className="btn btn-glass"
            onClick={onCancel}
          >
            Cancel
          </button>
          <button
            type="button"
            className="btn btn-danger"
            onClick={onConfirm}
          >
            <LogOut size={16} />
            <span>Logout</span>
          </button>
        </div>
      </div>
    </div>
  )
}
