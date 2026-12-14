import { useState } from 'react'
import { Dialog } from '../../components/Dialog'
import { reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, removeWebAuthn, webAuthnError } from './api'
import { SecurityConfirmationForm } from './SecurityConfirmationForm'
import type { ConfirmationMethod } from './confirmationMethods'

type Props = { id: number; name: string; onCancel: () => void; onComplete: () => Promise<void> }

export function RemovePasskey({ id, name, onCancel, onComplete }: Props) {
  const [verifying, setVerifying] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function remove(method: ConfirmationMethod, proof: string) {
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
    } finally { setBusy(false) }
  }

  return <Dialog labelledBy="remove-passkey-heading" busy={busy} onCancel={onCancel}><section aria-labelledby="remove-passkey-heading">
    <h2 id="remove-passkey-heading">Remove security method</h2>
    {error && <p role="alert">{error}</p>}
    {!verifying ? <>
      <p>Remove <strong>{name}</strong>? Removing it signs you out. If it is your last security method, your recovery codes will also be removed.</p>
      <p>If your account requires a security method, you must keep at least one available method.</p>
      <button type="button" disabled={busy} onClick={() => { setError(''); setVerifying(true) }}>Continue</button>
      <button type="button" autoFocus disabled={busy} onClick={onCancel}>Cancel</button>
    </> : <SecurityConfirmationForm busy={busy} preferred="webauthn" description={`Verify your identity to remove ${name}. It has not been removed yet. Using a recovery code consumes it.`}
      submitLabel="Verify and remove" onConfirm={(method, proof) => { void remove(method, proof) }}
      onBack={() => { setVerifying(false); setError('') }} onCancel={onCancel} />}
  </section></Dialog>
}
