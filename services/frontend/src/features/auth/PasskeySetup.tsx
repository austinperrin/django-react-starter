import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import {
  enrollWebAuthn, ensureWebAuthnAvailable, getRecoveryCodes, reauthenticatePassword, reauthenticateRecovery,
  reauthenticateTotp, reauthenticateWebAuthn, webAuthnError,
} from './api'
import { availableRecoveryCodes, enrollmentConfirmationMethods, type ConfirmationMethod, type SecurityMethodAvailability } from './confirmationMethods'

type Props = { methods: SecurityMethodAvailability[]; onCancel: () => void; onComplete: () => Promise<void> }

export function PasskeySetup({ methods, onCancel, onComplete }: Props) {
  const [options, setOptions] = useState<ConfirmationMethod[] | null>(methods.length ? null : ['password'])
  const [method, setMethod] = useState<ConfirmationMethod>(methods.length ? 'totp' : 'password')
  const [proof, setProof] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!methods.length) return
    let active = true
    getRecoveryCodes().then((result) => {
      if (!active) return
      if (result.status !== 200) throw new Error('Unavailable')
      const available = enrollmentConfirmationMethods(methods, availableRecoveryCodes(result.data))
      setOptions(available)
      if (available[0]) setMethod(available[0])
    }).catch(() => { if (active) setError('Confirmation methods could not be loaded. Close this dialog and try again.') })
    return () => { active = false }
  }, [methods])

  async function setup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !options?.includes(method)) return
    try { ensureWebAuthnAvailable('create') }
    catch (cause) { setError(cause instanceof Error ? cause.message : 'Security key setup is unavailable.'); return }
    setBusy(true); setError('')
    let submitting = false
    try {
      const authenticate = method === 'totp' ? reauthenticateTotp :
        method === 'recovery' ? reauthenticateRecovery : reauthenticatePassword
      const confirmed = method === 'webauthn' ? await reauthenticateWebAuthn() : await authenticate(proof)
      if (confirmed.status !== 200) {
        setError(confirmed.errorMessage ?? 'Identity confirmation failed. Try again.')
        return
      }
      submitting = true
      const result = await enrollWebAuthn(name.trim())
      if (result.status !== 200) {
        setError(result.errorMessage ?? 'The security key could not be added. Confirm your identity and try again.')
        return
      }
      await onComplete()
    } catch (cause) {
      setError(cause instanceof DOMException && cause.name === 'NotAllowedError' ? webAuthnError(cause) :
        submitting ? 'Setup could not be completed. Sign in again and check your security methods before retrying.' :
          method === 'webauthn' ? webAuthnError(cause) : 'Identity confirmation could not be completed. Try again.')
    } finally { setProof(''); setBusy(false) }
  }

  return <Dialog labelledBy="passkey-setup-heading" busy={busy} onCancel={onCancel}><form onSubmit={setup}>
    <h2 id="passkey-setup-heading">Add a security key or passkey</h2>
    <p>Confirm your identity, then follow your browser’s instructions. Adding a security method signs you out.</p>
    {error && <p role="alert">{error}</p>}
    <label htmlFor="passkey-name">Name (optional)</label>
    <input autoFocus id="passkey-name" maxLength={150} value={name} onChange={(event) => setName(event.target.value)} />
    {!options && !error && <p role="status">Loading confirmation methods…</p>}
    {options?.length === 0 && <p>No usable confirmation method is available. Contact an administrator for account recovery.</p>}
    {options && options.length > 0 && <><label htmlFor="passkey-proof-method">Confirmation method</label>
    <select id="passkey-proof-method" value={method} onChange={(event) => { setMethod(event.target.value as ConfirmationMethod); setProof(''); setError('') }}>
      {options.includes('password') && <option value="password">Password</option>}
      {options.includes('totp') && <option value="totp">Authenticator code</option>}
      {options.includes('webauthn') && <option value="webauthn">Security key or passkey</option>}
      {options.includes('recovery') && <option value="recovery">Recovery code</option>}
    </select>
    {method !== 'webauthn' && <><label htmlFor="passkey-proof">{method === 'password' ? 'Password' : 'Code'}</label>
    <input id="passkey-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
    <button type="submit" disabled={busy}>Verify and add</button></>}
    <button type="button" disabled={busy} onClick={onCancel}>Cancel</button>
  </form></Dialog>
}
