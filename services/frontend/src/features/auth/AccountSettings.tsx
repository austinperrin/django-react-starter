import { useRef, useState, type FormEvent } from 'react'
import { RecoveryCodes } from './RecoveryCodes'
import { SecurityMethods } from './SecurityMethods'
import { Dialog } from '../../components/Dialog'
import {
  changePassword, completeEmailChange, deactivateAccount, reauthenticatePassword,
  reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, requestEmailChange, updateProfile, webAuthnError,
  type AccountState, type ApiResult,
} from './api'

type Props = {
  account: Extract<AccountState, { kind: 'signed-in' }>
  refresh: () => Promise<void>
  onSecurityChangeComplete: (action: 'enabled' | 'removed') => Promise<void>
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

export function AccountSettings({ account, refresh, onSecurityChangeComplete, view, onRecoveryCodesVisibilityChange }: Props) {
  const [username, setUsername] = useState(account.profile.username ?? '')
  const [email, setEmail] = useState('')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const confirmPasswordRef = useRef<HTMLInputElement>(null)
  const [proof, setProof] = useState('')
  const [proofType, setProofType] = useState('totp')
  const [pending, setPending] = useState<{ action: () => Promise<ApiResult>; success: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const match = window.location.pathname.match(/^\/account\/email\/change\/([^/]+)\/?$/)
  const [emailToken, setEmailToken] = useState(() => match ? decodeURIComponent(match[1]) : '')

  async function execute(action: () => Promise<ApiResult>, success: string, afterConfirmation = false) {
    const result = await action()
    if (result.status === 401) {
      if (afterConfirmation) setError('That confirmation did not authorize this change. Use an enrolled security method or sign in again.')
      setPending({ action, success })
      return
    }
    setPending(null)
    if (result.status >= 400) {
      setError(result.errorCode && messages[result.errorCode] || result.errorMessage ||
        'The request could not be completed. Try again.')
    } else {
      setMessage(success)
      await refresh()
    }
  }

  async function run(action: () => Promise<ApiResult>, success: string) {
    if (busy) return
    setBusy(true)
    setError('')
    setMessage('')
    try { await execute(action, success) }
    catch { setError('The account service is unavailable. Try again.') }
    finally { setBusy(false) }
  }

  function submitPasswordChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (newPassword !== confirmPassword) {
      setPasswordError('The new passwords do not match.')
      setConfirmPassword('')
      confirmPasswordRef.current?.focus()
      return
    }
    setPasswordError('')
    void run(() => changePassword(currentPassword, newPassword), 'Password changed. Sign in again.')
    setCurrentPassword(''); setNewPassword(''); setConfirmPassword('')
  }

  async function confirmIdentity(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !pending) return
    setBusy(true)
    setError('')
    let verified = false
    try {
      const action = proofType === 'totp' ? reauthenticateTotp :
        proofType === 'recovery' ? reauthenticateRecovery : reauthenticatePassword
      const result = proofType === 'webauthn' ? await reauthenticateWebAuthn() : await action(proof)
      if (result.status !== 200) setError(result.errorMessage ?? 'Identity confirmation failed. Sign in again if your session has expired.')
      else { verified = true; await execute(pending.action, pending.success, true) }
    } catch (cause) { setError(proofType === 'webauthn' && !verified ? webAuthnError(cause) : 'The request could not be completed. Check your account before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  return (
    <section aria-labelledby="settings-heading">
      <h2 id="settings-heading">{view === 'profile' ? 'Profile' : 'Security'}</h2>
      {error && !pending && <p role="alert">{error}</p>}
      {message && <p role="status">{message}</p>}
      {pending && <Dialog labelledBy="account-verification-heading" busy={busy} onCancel={() => { setPending(null); setProof(''); setError('') }}><form onSubmit={confirmIdentity}>
        <h3 id="account-verification-heading">Additional verification needed</h3>
        <p>Verify your identity to continue. Your change has not been saved yet.</p>
        <p>Use an enrolled security method, or your password if no method is enrolled.</p>
        {error && <p role="alert">{error}</p>}
        <label htmlFor="proof-type">Confirmation method</label>
        <select id="proof-type" value={proofType} onChange={(event) => { setProofType(event.target.value); setProof('') }}>
          <option value="totp">Authenticator code</option>
          <option value="webauthn">Security key or passkey</option>
          <option value="recovery">Recovery code</option>
          <option value="password">Password</option>
        </select>
        {proofType !== 'webauthn' && <><label htmlFor="proof">{proofType === 'password' ? 'Password' : 'Code'}</label>
        <input autoFocus id="proof" type={proofType === 'password' ? 'password' : 'text'} autoComplete={proofType === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
        <button type="submit" disabled={busy}>Verify and continue</button>
        <button type="button" disabled={busy} onClick={() => { setPending(null); setProof(''); setError('') }}>Cancel</button>
      </form></Dialog>}

      <div hidden={view !== 'profile'}>
        <p>Email: {account.profile.email ?? 'Not set'}</p>
        <form onSubmit={(event) => { event.preventDefault(); void run(() => updateProfile(username), 'Profile updated.') }}>
          <label htmlFor="username">Username</label>
          <input id="username" maxLength={150} value={username} onChange={(event) => setUsername(event.target.value)} />
          <button disabled={busy}>Save username</button>
        </form>
        <h3>Change email</h3>
        <p>You will be asked to confirm your identity when making this change.</p>
        <form onSubmit={(event) => { event.preventDefault(); void run(() => requestEmailChange(email), 'Check your new email address for a verification link.') }}>
          <label htmlFor="new-email">New email</label>
          <input id="new-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
          <button disabled={busy}>Send verification link</button>
        </form>
        {emailToken && <form onSubmit={(event) => { event.preventDefault(); void run(async () => { const result = await completeEmailChange(emailToken); if (result.status < 400) { setEmailToken(''); window.history.replaceState(null, '', '/') } return result }, 'Email changed. Sign in again if prompted.') }}>
          <p>Confirm your identity when prompted to complete your email change.</p>
          <button disabled={busy}>Verify new email</button>
        </form>}
        <h3>Deactivate account</h3>
        <p>Deactivating signs you out. You can request a verification link to reactivate your account later.</p>
        <button type="button" disabled={busy} onClick={() => { if (window.confirm('Deactivate your account?')) void run(deactivateAccount, 'Account deactivated.') }}>Deactivate account</button>
      </div>
      <div hidden={view !== 'security'}>
        <h3>Change password</h3>
        <form onSubmit={submitPasswordChange}>
          <label htmlFor="current-password">Current password</label>
          <input id="current-password" type="password" autoComplete="current-password" required value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} />
          <label htmlFor="new-password">New password</label>
          <input id="new-password" type="password" autoComplete="new-password" required value={newPassword} onChange={(event) => { setNewPassword(event.target.value); setPasswordError('') }} />
          <label htmlFor="confirm-new-password">Confirm new password</label>
          <input ref={confirmPasswordRef} id="confirm-new-password" type="password" autoComplete="new-password" required value={confirmPassword} aria-invalid={passwordError ? true : undefined} aria-describedby={passwordError ? 'confirm-password-error' : undefined} onChange={(event) => { setConfirmPassword(event.target.value); setPasswordError('') }} />
          {passwordError && <p id="confirm-password-error" role="alert">{passwordError}</p>}
          <button disabled={busy}>Change password</button>
        </form>
        <SecurityMethods onChangeComplete={onSecurityChangeComplete} />
        <RecoveryCodes onSaved={refresh} onVisibilityChange={onRecoveryCodesVisibilityChange} />
      </div>
    </section>
  )
}
