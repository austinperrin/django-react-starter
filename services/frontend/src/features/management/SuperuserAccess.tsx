import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, getManagedAccount, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError, setSuperuserAccess } from '../auth/api'

type Props = { accountId: string; email: string; onClose: () => void; onDenied: () => void; onSaved: () => void }

export function SuperuserAccess({ accountId, email, onClose, onDenied, onSaved }: Props) {
  const [current, setCurrent] = useState<boolean | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [stale, setStale] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getManagedAccount(accountId).then((result) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) { onDenied(); return }
      if (result.status !== 200 || typeof result.data.is_superuser !== 'boolean') throw new Error('Account unavailable')
      setCurrent(result.data.is_superuser)
    }).catch(() => { if (active) setError('Superuser status could not be loaded. Close and try again.') })
    return () => { active = false }
  }, [accountId, onDenied])

  async function changeAccess() {
    if (current === null) return
    const result = await setSuperuserAccess(accountId, !current, current)
    if (result.status === 401) { setConfirming(true); return }
    if (result.status === 403) { onDenied(); return }
    setConfirming(false)
    if (result.errorCode === 'stale_superuser' || result.status === 404) {
      setStale(true); setError('This account or its superuser status changed. Close and reopen it before continuing.'); return
    }
    if (result.status !== 200) { setError('Superuser status could not be updated. Try again.'); return }
    onSaved()
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || stale) return
    setBusy(true); setError('')
    try { await changeAccess() } catch { setError('The account service is unavailable. Check the account before trying again.') }
    finally { setBusy(false) }
  }

  async function verify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError('')
    let verified = false
    try {
      const authenticate = method === 'recovery' ? reauthenticateRecovery : method === 'password' ? reauthenticatePassword : reauthenticateTotp
      const result = method === 'webauthn' ? await reauthenticateWebAuthn() : await authenticate(method === 'password' ? proof : proof.trim())
      if (result.status !== 200) { setError(result.errorMessage ?? 'Identity confirmation failed. Try again.'); return }
      verified = true
      const authorized = await authorizeGrantChanges()
      if (authorized.status === 403) { onDenied(); return }
      if (authorized.status !== 200) { setError('Identity verification could not be completed. Sign in and try again.'); return }
      await changeAccess()
    } catch (cause) { setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The account service is unavailable. Check the account before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  return <Dialog labelledBy="superuser-access-heading" busy={busy} onCancel={onClose}><section aria-labelledby="superuser-access-heading">
    <h2 id="superuser-access-heading">Superuser access: {email}</h2>
    {error && <p role="alert">{error}</p>}
    {current === null && !error && <p role="status">Loading account…</p>}
    {current !== null && !confirming && <form onSubmit={submit}>
      <p>{current ? 'This account currently has superuser access.' : 'This account does not currently have superuser access.'}</p>
      <p>{current ? 'Removing superuser access removes its system-wide superuser authority.' : 'Granting superuser access allows system-wide administration, including management of accounts, roles, and permissions. A security method is required by default.'}</p>
      <p>The affected account will be signed out after this change.</p>
      <button type="submit" disabled={busy || stale}>{current ? 'Remove superuser access' : 'Grant superuser access'}</button>
      <button type="button" autoFocus disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {confirming && <form onSubmit={verify}>
      <h3>Additional verification needed</h3>
      <p>Verify your identity to change superuser access. The change has not been saved yet.</p>
      <label htmlFor="superuser-method">Confirmation method</label>
      <select id="superuser-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}><option value="totp">Authenticator code</option><option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option><option value="password">Password</option></select>
      {method !== 'webauthn' && <><label htmlFor="superuser-proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="superuser-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and {current ? 'remove' : 'grant'} access</button>
      <button type="button" disabled={busy} onClick={() => { setConfirming(false); setProof(''); setError('') }}>Back to review</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {current === null && <button type="button" disabled={busy} onClick={onClose}>Close</button>}
  </section></Dialog>
}
