import { useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, removeWebAuthn, webAuthnError } from './api'

type Props = { id: number; name: string; onCancel: () => void; onComplete: () => Promise<void> }

export function RemovePasskey({ id, name, onCancel, onComplete }: Props) {
  const [verifying, setVerifying] = useState(false)
  const [method, setMethod] = useState('webauthn')
  const [proof, setProof] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function remove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError('')
    let verified = false
    let removed = false
    try {
      const authenticate = method === 'recovery' ? reauthenticateRecovery : reauthenticateTotp
      const confirmed = method === 'webauthn' ? await reauthenticateWebAuthn() : await authenticate(proof.trim())
      if (confirmed.status !== 200) { setError(confirmed.errorMessage ?? 'Identity verification failed. Try again.'); return }
      verified = true
      const result = await removeWebAuthn(id)
      if (result.errorCode === 'last_required_factor') {
        setError('Your account requires a security method. Set up another available method or contact an administrator before removing this one.')
        return
      }
      if (result.status !== 200) { setError('The security method could not be removed. Refresh the page and try again.'); return }
      removed = true
      await onComplete()
    } catch (cause) {
      setError(removed ? 'Security method removed. Sign in again to continue.' :
        method === 'webauthn' && !verified ? webAuthnError(cause) : 'The account service is unavailable. Sign in again and check your security methods before retrying.')
    } finally { setProof(''); setBusy(false) }
  }

  return <Dialog labelledBy="remove-passkey-heading" busy={busy} onCancel={onCancel}><section aria-labelledby="remove-passkey-heading">
    <h2 id="remove-passkey-heading">Remove security method</h2>
    {error && <p role="alert">{error}</p>}
    {!verifying ? <>
      <p>Remove <strong>{name}</strong>? Removing it signs you out. If it is your last security method, your recovery codes will also be removed.</p>
      <p>If your account requires a security method, you must keep at least one available method.</p>
      <button type="button" disabled={busy} onClick={() => { setError(''); setVerifying(true) }}>Continue</button>
      <button type="button" autoFocus disabled={busy} onClick={onCancel}>Cancel</button>
    </> : <form onSubmit={remove}>
      <h3>Additional verification needed</h3>
      <p>Verify your identity to remove {name}. It has not been removed yet. Using a recovery code consumes it.</p>
      <label htmlFor="remove-passkey-method">Confirmation method</label>
      <select id="remove-passkey-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof(''); setError('') }}>
        <option value="webauthn">Security key or passkey</option><option value="totp">Authenticator code</option><option value="recovery">Recovery code</option>
      </select>
      {method !== 'webauthn' && <><label htmlFor="remove-passkey-proof">{method === 'totp' ? 'Authenticator code' : 'Recovery code'}</label>
      <input autoFocus id="remove-passkey-proof" type="text" autoComplete="one-time-code" required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and remove</button>
      <button type="button" disabled={busy} onClick={() => { setVerifying(false); setProof(''); setError('') }}>Back to review</button>
      <button type="button" disabled={busy} onClick={onCancel}>Cancel</button>
    </form>}
  </section></Dialog>
}
