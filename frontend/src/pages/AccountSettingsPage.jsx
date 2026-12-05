import { useEffect, useState, useCallback } from 'react'
import {
  User,
  Lock,
  Database,
  AlertTriangle,
  Eye,
  EyeOff,
  CheckCircle2,
  Loader2,
  Download,
  Trash2,
  LogOut,
  ShieldAlert,
  RefreshCw,
  Info,
} from 'lucide-react'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || ''

const SECTIONS = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'security', label: 'Security', icon: Lock },
  { id: 'privacy', label: 'Data & Privacy', icon: Database },
  { id: 'danger', label: 'Danger Zone', icon: ShieldAlert },
]

function getInitials(name) {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return 'U'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

function formatApiError(res, data, method, url, onSessionExpired) {
  if (import.meta.env.DEV) {
    console.error(`[ScamLens API Error] ${method} ${url} -> HTTP ${res.status}`, data)
  }
  if (res.status === 401) {
    if (data?.error === 'UNAUTHENTICATED') {
      onSessionExpired()
      return 'Your session has expired. Please sign in again.'
    }
    return data?.message || 'Authentication failed. Please check your credentials.'
  }
  if (res.status === 403) {
    return 'Access denied. You do not have permission to perform this action.'
  }
  if (res.status === 404) {
    return import.meta.env.DEV
      ? `API resource not found: ${method} ${url} (404). Ensure the Flask backend on port 5001 is restarted.`
      : 'Requested account resource was not found.'
  }
  if (res.status >= 500) {
    return 'A server error occurred while processing your request. Please try again.'
  }
  return data?.message || `Request failed (${res.status}).`
}

export default function AccountSettingsPage({
  user,
  onUserUpdated,
  onLoggedOutAll,
  onAccountDeleted,
  onSessionExpired,
}) {
  const [activeSection, setActiveSection] = useState('profile')
  const [profile, setProfile] = useState(user || null)
  const [stats, setStats] = useState({ active_sessions: null, analysis_count: null })
  const [loadingProfile, setLoadingProfile] = useState(true)
  const [profileLoadError, setProfileLoadError] = useState('')

  // Profile form state
  const [fullName, setFullName] = useState(user?.full_name || '')
  const [profileSaving, setProfileSaving] = useState(false)
  const [profileMsg, setProfileMsg] = useState({ type: '', text: '' })

  // Security: Change password
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmNewPassword, setConfirmNewPassword] = useState('')
  const [showPasswords, setShowPasswords] = useState(false)
  const [pwSaving, setPwSaving] = useState(false)
  const [pwMsg, setPwMsg] = useState({ type: '', text: '' })

  // Security: Logout all devices
  const [confirmLogoutAll, setConfirmLogoutAll] = useState(false)
  const [logoutAllBusy, setLogoutAllBusy] = useState(false)

  // Data & Privacy
  const [exportBusy, setExportBusy] = useState(false)
  const [confirmClearHistory, setConfirmClearHistory] = useState(false)
  const [clearBusy, setClearBusy] = useState(false)
  const [privacyMsg, setPrivacyMsg] = useState({ type: '', text: '' })

  // Danger Zone: Delete account
  const [deletePassword, setDeletePassword] = useState('')
  const [deleteConfirmText, setDeleteConfirmText] = useState('')
  const [showDeletePw, setShowDeletePw] = useState(false)
  const [showDeleteModal, setShowDeleteModal] = useState(false)
  const [deleteBusy, setDeleteBusy] = useState(false)
  const [deleteError, setDeleteError] = useState('')

  const fetchProfile = useCallback(async () => {
    const url = `${API_BASE_URL}/api/account/profile`
    setLoadingProfile(true)
    setProfileLoadError('')
    try {
      const res = await fetch(url, { credentials: 'include' })
      const data = await res.json().catch(() => null)
      if (!res.ok || !data?.user) {
        const msg = formatApiError(res, data, 'GET', url, onSessionExpired)
        setProfileLoadError(msg)
        return
      }
      setProfile(data.user)
      setFullName(data.user.full_name || '')
      if (data.stats) {
        setStats(data.stats)
      }
    } catch (err) {
      if (import.meta.env.DEV) {
        console.error(`[ScamLens Network Error] GET ${url}`, err)
      }
      setProfileLoadError(
        import.meta.env.DEV
          ? 'Unable to reach the ScamLens backend on port 5001.'
          : 'Unable to reach the ScamLens backend API. Verify VITE_API_BASE_URL is configured.'
      )
    } finally {
      setLoadingProfile(false)
    }
  }, [onSessionExpired])

  useEffect(() => {
    fetchProfile()
  }, [fetchProfile])

  const handleSaveProfile = async (e) => {
    e.preventDefault()
    setProfileMsg({ type: '', text: '' })

    const trimmed = fullName.trim()
    if (trimmed.length < 2 || trimmed.length > 100) {
      setProfileMsg({ type: 'error', text: 'Full name must be between 2 and 100 characters.' })
      return
    }

    const url = `${API_BASE_URL}/api/account/profile`
    setProfileSaving(true)
    try {
      const res = await fetch(url, {
        method: 'PATCH',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name: trimmed }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'PATCH', url, onSessionExpired))
      }
      setProfile(data.user)
      setFullName(data.user.full_name)
      onUserUpdated(data.user)
      setProfileMsg({ type: 'success', text: 'Profile updated and saved to SQLite.' })
    } catch (err) {
      setProfileMsg({ type: 'error', text: err.message || 'Unable to update profile.' })
    } finally {
      setProfileSaving(false)
    }
  }

  const handleCancelProfile = () => {
    setFullName(profile?.full_name || '')
    setProfileMsg({ type: '', text: '' })
  }

  const handleChangePassword = async (e) => {
    e.preventDefault()
    setPwMsg({ type: '', text: '' })

    if (!currentPassword) {
      setPwMsg({ type: 'error', text: 'Current password is required.' })
      return
    }
    if (newPassword.length < 8 || !/[A-Za-z]/.test(newPassword) || !/\d/.test(newPassword)) {
      setPwMsg({
        type: 'error',
        text: 'New password must be at least 8 characters and include a letter and a number.',
      })
      return
    }
    if (newPassword !== confirmNewPassword) {
      setPwMsg({ type: 'error', text: 'New passwords do not match.' })
      return
    }

    const url = `${API_BASE_URL}/api/account/change-password`
    setPwSaving(true)
    try {
      const res = await fetch(url, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
          confirm_password: confirmNewPassword,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'POST', url, onSessionExpired))
      }
      setCurrentPassword('')
      setNewPassword('')
      setConfirmNewPassword('')
      setPwMsg({
        type: 'success',
        text: 'Password updated successfully. Your current session remains active; use Logout From All Devices below if you want to sign out everywhere.',
      })
    } catch (err) {
      setPwMsg({ type: 'error', text: err.message || 'Unable to update password.' })
    } finally {
      setPwSaving(false)
    }
  }

  const handleLogoutAllDevices = async () => {
    const url = `${API_BASE_URL}/api/account/logout-all`
    setLogoutAllBusy(true)
    try {
      const res = await fetch(url, {
        method: 'POST',
        credentials: 'include',
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'POST', url, onSessionExpired))
      }
      setConfirmLogoutAll(false)
      onLoggedOutAll()
    } catch (err) {
      setPwMsg({ type: 'error', text: err.message || 'Unable to log out all devices.' })
      setLogoutAllBusy(false)
    }
  }

  const handleExportHistory = async () => {
    const url = `${API_BASE_URL}/api/account/export-history`
    setPrivacyMsg({ type: '', text: '' })
    setExportBusy(true)
    try {
      const res = await fetch(url, { credentials: 'include' })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'GET', url, onSessionExpired))
      }
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
      const dlUrl = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = dlUrl
      link.download = 'scamlens-personal-history.json'
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(dlUrl)
      setPrivacyMsg({ type: 'success', text: `Exported ${data.count} analysis record(s).` })
    } catch (err) {
      setPrivacyMsg({ type: 'error', text: err.message || 'Unable to export history.' })
    } finally {
      setExportBusy(false)
    }
  }

  const handleClearHistory = async () => {
    const url = `${API_BASE_URL}/api/account/history`
    setPrivacyMsg({ type: '', text: '' })
    setClearBusy(true)
    try {
      const res = await fetch(url, {
        method: 'DELETE',
        credentials: 'include',
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'DELETE', url, onSessionExpired))
      }
      setConfirmClearHistory(false)
      setStats((prev) => ({ ...prev, analysis_count: 0 }))
      setPrivacyMsg({ type: 'success', text: `Cleared ${data.deleted_count} personal analysis record(s).` })
    } catch (err) {
      setPrivacyMsg({ type: 'error', text: err.message || 'Unable to clear history.' })
    } finally {
      setClearBusy(false)
    }
  }

  const handleOpenDeleteModal = (e) => {
    e.preventDefault()
    setDeleteError('')
    if (!deletePassword) {
      setDeleteError('Current password is required to delete your account.')
      return
    }
    if (deleteConfirmText !== 'DELETE') {
      setDeleteError('Please type DELETE in all caps to confirm permanent deletion.')
      return
    }
    setShowDeleteModal(true)
  }

  const handleConfirmDeleteAccount = async () => {
    const url = `${API_BASE_URL}/api/account`
    setDeleteBusy(true)
    setDeleteError('')
    try {
      const res = await fetch(url, {
        method: 'DELETE',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          current_password: deletePassword,
          confirmation: deleteConfirmText,
        }),
      })
      const data = await res.json().catch(() => null)
      if (!res.ok) {
        throw new Error(formatApiError(res, data, 'DELETE', url, onSessionExpired))
      }
      setShowDeleteModal(false)
      onAccountDeleted()
    } catch (err) {
      setShowDeleteModal(false)
      setDeleteError(err.message || 'Unable to delete account.')
      setDeleteBusy(false)
    }
  }

  return (
    <div className="settings-page">
      <div className="page-header">
        <div>
          <span className="section-tag">Account Management</span>
          <h1>Account Settings</h1>
          <p className="muted">
            Manage your profile, password, active sessions, personal data, and account lifecycle.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-glass btn-sm"
          onClick={fetchProfile}
          disabled={loadingProfile}
        >
          <RefreshCw size={14} className={loadingProfile ? 'spin' : ''} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Section Navigation */}
      <div className="tabs-bar" role="tablist" aria-label="Account Settings Sections">
        {SECTIONS.map((sec) => {
          const Icon = sec.icon
          return (
            <button
              key={sec.id}
              type="button"
              role="tab"
              aria-selected={activeSection === sec.id}
              className={`tab-btn ${activeSection === sec.id ? 'active' : ''}`}
              onClick={() => setActiveSection(sec.id)}
            >
              <Icon size={16} />
              <span>{sec.label}</span>
            </button>
          )
        })}
      </div>

      {profileLoadError && (
        <div className="error-banner" role="alert" style={{ marginBottom: 20 }}>
          <AlertTriangle size={18} />
          <span>{profileLoadError}</span>
        </div>
      )}

      <div className="settings-content">
        {/* A. PROFILE */}
        {activeSection === 'profile' && (
          <section className="glass-card settings-card">
            <div className="profile-avatar-row">
              <div className="avatar-circle" aria-hidden="true">
                {getInitials(profile?.full_name || fullName)}
              </div>
              <div>
                <h2>{profile?.full_name || 'Your Profile'}</h2>
                <div className="badge-row">
                  <span className="status-chip">Active Registered Account</span>
                  {loadingProfile && <span className="muted-sm">Syncing...</span>}
                </div>
              </div>
            </div>

            <form className="auth-form" onSubmit={handleSaveProfile}>
              <div className="field-group">
                <label htmlFor="settings-name" className="field-label">Full Name</label>
                <input
                  id="settings-name"
                  type="text"
                  className="text-input single-line"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  maxLength={100}
                />
              </div>

              <div className="field-group">
                <label htmlFor="settings-email" className="field-label">Email Address</label>
                <input
                  id="settings-email"
                  type="email"
                  className="text-input single-line disabled-input"
                  value={profile?.email || ''}
                  disabled
                  readOnly
                />
                <span className="muted-sm">
                  Email changes are unavailable until email verification is implemented.
                </span>
              </div>

              <div className="field-group">
                <span className="field-label">Account Created</span>
                <span className="muted">
                  {profile?.created_at ? new Date(profile.created_at).toLocaleString() : '—'}
                </span>
              </div>

              {profileMsg.text && (
                <div className={profileMsg.type === 'error' ? 'error-banner' : 'success-banner'} role="status">
                  {profileMsg.type === 'error' ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}
                  <span>{profileMsg.text}</span>
                </div>
              )}

              <div className="form-buttons">
                <button
                  type="button"
                  className="btn btn-glass"
                  onClick={handleCancelProfile}
                  disabled={profileSaving}
                >
                  Cancel
                </button>
                <button type="submit" className="btn btn-primary" disabled={profileSaving}>
                  {profileSaving && <Loader2 size={16} className="spin" />}
                  <span>{profileSaving ? 'Saving...' : 'Save Changes'}</span>
                </button>
              </div>
            </form>
          </section>
        )}

        {/* B. SECURITY */}
        {activeSection === 'security' && (
          <div className="settings-stack">
            <section className="glass-card settings-card">
              <h2>Change Password</h2>
              <p className="muted">Verify your current password before setting a new password.</p>

              <form className="auth-form" onSubmit={handleChangePassword}>
                <div className="field-group">
                  <label htmlFor="sec-current-pw" className="field-label">Current Password</label>
                  <div className="password-wrap">
                    <input
                      id="sec-current-pw"
                      type={showPasswords ? 'text' : 'password'}
                      className="text-input single-line"
                      value={currentPassword}
                      onChange={(e) => setCurrentPassword(e.target.value)}
                      autoComplete="current-password"
                    />
                    <button
                      type="button"
                      className="pw-toggle"
                      aria-label={showPasswords ? 'Hide passwords' : 'Show passwords'}
                      onClick={() => setShowPasswords((v) => !v)}
                    >
                      {showPasswords ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                </div>

                <div className="field-group">
                  <label htmlFor="sec-new-pw" className="field-label">
                    New Password (min 8 chars, letters &amp; numbers)
                  </label>
                  <input
                    id="sec-new-pw"
                    type={showPasswords ? 'text' : 'password'}
                    className="text-input single-line"
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    autoComplete="new-password"
                  />
                </div>

                <div className="field-group">
                  <label htmlFor="sec-confirm-pw" className="field-label">Confirm New Password</label>
                  <input
                    id="sec-confirm-pw"
                    type={showPasswords ? 'text' : 'password'}
                    className="text-input single-line"
                    value={confirmNewPassword}
                    onChange={(e) => setConfirmNewPassword(e.target.value)}
                    autoComplete="new-password"
                  />
                </div>

                {pwMsg.text && (
                  <div className={pwMsg.type === 'error' ? 'error-banner' : 'success-banner'} role="status">
                    {pwMsg.type === 'error' ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}
                    <span>{pwMsg.text}</span>
                  </div>
                )}

                <div className="form-buttons">
                  <button type="submit" className="btn btn-primary" disabled={pwSaving}>
                    {pwSaving && <Loader2 size={16} className="spin" />}
                    <span>{pwSaving ? 'Updating...' : 'Update Password'}</span>
                  </button>
                </div>
              </form>
            </section>

            <section className="glass-card settings-card">
              <h2>Session Management</h2>
              <p className="muted">
                Active server-managed sessions for this account:{' '}
                <strong>{stats.active_sessions !== null ? stats.active_sessions : '—'}</strong>.
                Revoking all sessions signs out every browser and device immediately.
              </p>

              {!confirmLogoutAll ? (
                <div>
                  <button
                    type="button"
                    className="btn btn-glass"
                    onClick={() => setConfirmLogoutAll(true)}
                  >
                    <LogOut size={16} />
                    <span>Logout From All Devices</span>
                  </button>
                </div>
              ) : (
                <div className="confirm-box">
                  <p>This will revoke all active sessions (including this one) and return you to Sign In. Continue?</p>
                  <div className="form-buttons">
                    <button
                      type="button"
                      className="btn btn-glass btn-sm"
                      onClick={() => setConfirmLogoutAll(false)}
                      disabled={logoutAllBusy}
                    >
                      Cancel
                    </button>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      onClick={handleLogoutAllDevices}
                      disabled={logoutAllBusy}
                    >
                      {logoutAllBusy ? 'Revoking...' : 'Confirm Logout All'}
                    </button>
                  </div>
                </div>
              )}
            </section>
          </div>
        )}

        {/* C. DATA & PRIVACY */}
        {activeSection === 'privacy' && (
          <div className="settings-stack">
            <section className="glass-card settings-card">
              <h2>Data &amp; Privacy</h2>
              <p className="muted">
                Personal records currently stored in SQLite:{' '}
                <strong>{stats.analysis_count !== null ? stats.analysis_count : '—'}</strong>.
              </p>

              {privacyMsg.text && (
                <div className={privacyMsg.type === 'error' ? 'error-banner' : 'success-banner'} role="status">
                  {privacyMsg.type === 'error' ? <AlertTriangle size={17} /> : <CheckCircle2 size={17} />}
                  <span>{privacyMsg.text}</span>
                </div>
              )}

              <div className="privacy-actions">
                <div className="privacy-row">
                  <div>
                    <strong>Export Personal Analysis History</strong>
                    <p className="muted-sm">Download only your saved threat reports as a sanitised JSON file.</p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-glass"
                    onClick={handleExportHistory}
                    disabled={exportBusy}
                  >
                    {exportBusy ? <Loader2 size={16} className="spin" /> : <Download size={16} />}
                    <span>{exportBusy ? 'Exporting...' : 'Export JSON'}</span>
                  </button>
                </div>

                <div className="privacy-row">
                  <div>
                    <strong>Clear Personal Analysis History</strong>
                    <p className="muted-sm">
                      Permanently delete{' '}
                      {stats.analysis_count !== null ? `${stats.analysis_count} personal record(s)` : 'all your saved records'}.
                      Other users&apos; records are never affected.
                    </p>
                  </div>
                  {!confirmClearHistory ? (
                    <button
                      type="button"
                      className="btn btn-danger"
                      onClick={() => setConfirmClearHistory(true)}
                    >
                      <Trash2 size={16} />
                      <span>Clear History</span>
                    </button>
                  ) : (
                    <div className="form-buttons">
                      <button
                        type="button"
                        className="btn btn-glass btn-sm"
                        onClick={() => setConfirmClearHistory(false)}
                        disabled={clearBusy}
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        className="btn btn-danger btn-sm"
                        onClick={handleClearHistory}
                        disabled={clearBusy}
                      >
                        {clearBusy ? 'Clearing...' : 'Confirm Clear'}
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </section>

            <section className="glass-card settings-card">
              <div className="result-card-header" style={{ marginBottom: 0 }}>
                <Info size={18} className="cyan" />
                <h2>How ScamLens Handles Your Data</h2>
              </div>
              <ul className="rec-list" style={{ marginBottom: 0 }}>
                <li>
                  <strong>What is stored:</strong> Sanitised analysis summaries, risk scores, findings, recommendations, and hashed passwords. Raw OTPs, PINs, passwords, and uploaded QR image binaries are never stored.
                </li>
                <li>
                  <strong>Registered vs. Guest mode:</strong> Registered accounts store personal history scoped strictly by your user ID. Guest analyses run in real time and are never saved to SQLite.
                </li>
                <li>
                  <strong>Account deletion:</strong> Deleting your account permanently removes your user record, active sessions, and personal analysis history in a single database transaction.
                </li>
              </ul>
            </section>
          </div>
        )}

        {/* D. DANGER ZONE */}
        {activeSection === 'danger' && (
          <section className="glass-card settings-card danger-zone-card">
            <div className="danger-header">
              <ShieldAlert size={20} className="danger-icon" />
              <h2>Danger Zone — Delete Account</h2>
            </div>
            <p className="muted">
              <strong>Warning: Account deletion is permanent and cannot be undone.</strong>{' '}
              Your account, active sessions, and all personal analysis history will be permanently deleted.
            </p>

            <form className="auth-form" onSubmit={handleOpenDeleteModal}>
              <div className="field-group">
                <label htmlFor="del-password" className="field-label">Current Password</label>
                <div className="password-wrap">
                  <input
                    id="del-password"
                    type={showDeletePw ? 'text' : 'password'}
                    className="text-input single-line"
                    placeholder="Enter your current password"
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    autoComplete="current-password"
                  />
                  <button
                    type="button"
                    className="pw-toggle"
                    aria-label={showDeletePw ? 'Hide password' : 'Show password'}
                    onClick={() => setShowDeletePw((v) => !v)}
                  >
                    {showDeletePw ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>
              </div>

              <div className="field-group">
                <label htmlFor="del-confirm" className="field-label">
                  Type <code>DELETE</code> to confirm
                </label>
                <input
                  id="del-confirm"
                  type="text"
                  className="text-input single-line"
                  placeholder="DELETE"
                  value={deleteConfirmText}
                  onChange={(e) => setDeleteConfirmText(e.target.value)}
                />
              </div>

              {deleteError && (
                <div className="error-banner" role="alert">
                  <AlertTriangle size={17} />
                  <span>{deleteError}</span>
                </div>
              )}

              <div>
                <button type="submit" className="btn btn-danger" disabled={deleteBusy}>
                  <Trash2 size={16} />
                  <span>Delete Account Permanently</span>
                </button>
              </div>
            </form>
          </section>
        )}
      </div>

      {/* Final Confirmation Modal for Account Deletion */}
      {showDeleteModal && (
        <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="delete-acct-title">
          <div className="glass-card modal-card danger-zone-card">
            <div className="modal-header">
              <ShieldAlert size={22} className="danger-icon" />
              <h2 id="delete-acct-title">Confirm Permanent Account Deletion</h2>
            </div>
            <p className="muted">
              Are you sure? This will permanently erase your ScamLens account, revoke all sessions, and delete all your saved analysis history.
            </p>
            <div className="modal-actions-row">
              <button
                type="button"
                className="btn btn-glass"
                onClick={() => setShowDeleteModal(false)}
                disabled={deleteBusy}
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-danger"
                onClick={handleConfirmDeleteAccount}
                disabled={deleteBusy}
              >
                {deleteBusy ? <Loader2 size={16} className="spin" /> : <Trash2 size={16} />}
                <span>{deleteBusy ? 'Deleting...' : 'Yes, Delete My Account'}</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
