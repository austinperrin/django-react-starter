import { useState, type FormEvent } from 'react'
import { RecoveryCodes } from './RecoveryCodes'
import {
  changePassword, completeEmailChange, deactivateAccount, reauthenticatePassword,
  reauthenticateRecovery, reauthenticateTotp, requestEmailChange, updateProfile,
  type AccountState, type ApiResult,
} from './api'

type Props = {
  account: Extract<AccountState, { kind: 'signed-in' }>
  refresh: () => Promise<void>
  view: 'profile' | 'security'
  onRecoveryCodesVisibilityChange: (visible: boolean) => void
}

const messages: Record<string, string> = {
  username_unavailable: 'That username is already in use.',
  address_unchanged: 'Enter a different email address.',
  address_unavailable: 'That email address is already in use.',
  last_superuser: 'The last active administrator cannot deactivate their account.',
  invalid_verification: 'The verification link is invalid or has expired.',
}

export function AccountSettings({ account, refresh, view, onRecoveryCodesVisibilityChange }: Props) {
  const [username, setUsername] = useState(account.profile.username ?? '')
  const [email, setEmail] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [proof, setProof] = useState('')
  const [proofType, setProofType] = useState('password')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const match = window.location.pathname.match(/^\/account\/email\/change\/([^/]+)\/?$/)
  const [emailToken, setEmailToken] = useState(() => match ? decodeURIComponent(match[1]) : '')

  async function run(action: () => Promise<ApiResult>, success: string) {
    if (busy) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await action()
      if (result.status >= 400) {
        setError(result.errorCode && messages[result.errorCode] || result.errorMessage ||
          (result.status === 401 ? 'Your session may have expired. Sign in again.' :
            'The request could not be completed. Confirm your identity and try again.'))
      } else {
        setMessage(success)
        await refresh()
      }
    } catch {
      setError('The account service is unavailable. Try again.')
    } finally {
      setBusy(false)
    }
  }

  async function confirmIdentity(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const action = proofType === 'totp' ? reauthenticateTotp :
        proofType === 'recovery' ? reauthenticateRecovery : reauthenticatePassword
      const result = await action(proof)
      if (result.status >= 400) setError(result.errorMessage ?? 'Identity confirmation failed.')
      else setMessage('Identity confirmed. You can now make sensitive changes.')
    } catch {
      setError('The account service is unavailable. Try again.')
    } finally {
      setProof('')
      setBusy(false)
    }
  }

  return (
    <section aria-labelledby="settings-heading">
      <h2 id="settings-heading">{view === 'profile' ? 'Profile' : 'Security'}</h2>
      {error && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      <div hidden={view !== 'profile'}>
        <p>Email: {account.profile.email ?? 'Not set'}</p>
        <form onSubmit={(event) => { event.preventDefault(); void run(() => updateProfile(username), 'Profile updated.') }}>
          <label htmlFor="username">Username</label>
          <input id="username" maxLength={150} value={username} onChange={(event) => setUsername(event.target.value)} />
          <button disabled={busy}>Save username</button>
        </form>
        <h3>Change email</h3>
        <p>Confirm your identity in Security before changing your email or deactivating your account.</p>
        <form onSubmit={(event) => { event.preventDefault(); void run(() => requestEmailChange(email), 'Check your new email address for a verification link.') }}>
          <label htmlFor="new-email">New email</label>
          <input id="new-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
          <button disabled={busy}>Send verification link</button>
        </form>
        {emailToken && <form onSubmit={(event) => { event.preventDefault(); void run(async () => { const result = await completeEmailChange(emailToken); if (result.status < 400) { setEmailToken(''); window.history.replaceState(null, '', '/') } return result }, 'Email changed. Sign in again if prompted.') }}>
          <p>Confirm your identity in Security, then return here to complete your email change.</p>
          <button disabled={busy}>Verify new email</button>
        </form>}
        <h3>Deactivate account</h3>
        <p>Deactivating signs you out. You can request a verification link to reactivate your account later.</p>
        <button type="button" disabled={busy} onClick={() => { if (window.confirm('Deactivate your account?')) void run(deactivateAccount, 'Account deactivated.') }}>Deactivate account</button>
      </div>
      <div hidden={view !== 'security'}>
        <h3>Confirm your identity</h3>
        <p>Confirm your identity before changing your password or email, or deactivating your account. If you have a security method enrolled, use an authenticator or recovery code.</p>
        <form onSubmit={confirmIdentity}>
          <label htmlFor="proof-type">Confirmation method</label>
          <select id="proof-type" value={proofType} onChange={(event) => { setProofType(event.target.value); setProof('') }}>
            <option value="password">Password</option>
            <option value="totp">Authenticator code</option>
            <option value="recovery">Recovery code</option>
          </select>
          <label htmlFor="proof">{proofType === 'password' ? 'Password' : 'Code'}</label>
          <input id="proof" type={proofType === 'password' ? 'password' : 'text'} autoComplete={proofType === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} />
          <button disabled={busy}>Confirm identity</button>
        </form>
        <h3>Change password</h3>
        <form onSubmit={(event) => { event.preventDefault(); void run(() => changePassword(currentPassword, newPassword), 'Password changed. Sign in again.'); setCurrentPassword(''); setNewPassword('') }}>
          <label htmlFor="current-password">Current password</label>
          <input id="current-password" type="password" autoComplete="current-password" required value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} />
          <label htmlFor="new-password">New password</label>
          <input id="new-password" type="password" autoComplete="new-password" required value={newPassword} onChange={(event) => setNewPassword(event.target.value)} />
          <button disabled={busy}>Change password</button>
        </form>
        <RecoveryCodes onSaved={refresh} onVisibilityChange={onRecoveryCodesVisibilityChange} />
      </div>
    </section>
  )
}
