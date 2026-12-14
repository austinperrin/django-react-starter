import { useEffect, useState } from 'react'
import { Dialog } from '../../components/Dialog'
import { generateRecoveryCodes, getRecoveryCodes, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError } from './api'
import { SecurityConfirmationForm } from './SecurityConfirmationForm'
import type { ConfirmationMethod } from './confirmationMethods'

type Props = { onSaved: () => Promise<void>; onVisibilityChange: (visible: boolean) => void }

export function RecoveryCodes({ onSaved, onVisibilityChange }: Props) {
  const [remaining, setRemaining] = useState<number | null>(null)
  const [available, setAvailable] = useState(false)
  const [locked, setLocked] = useState(false)
  const [codes, setCodes] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getRecoveryCodes().then((result) => {
      if (!active) return
      if (result.status === 200 && typeof result.data.remaining === 'number' && typeof result.data.locked === 'boolean') {
        setAvailable(true)
        setRemaining(result.data.remaining)
        setLocked(result.data.locked)
      } else if (result.status !== 409) {
        setError('Recovery code status could not be loaded. Sign in again if your session has expired.')
      }
    }).catch(() => { if (active) setError('Recovery code status could not be loaded.') })
    return () => { active = false }
  }, [])

  async function generate(method: ConfirmationMethod, proof: string) {
    if (busy) return
    setBusy(true)
    setError('')
    let verified = false
    try {
      const authenticate = method === 'totp' ? reauthenticateTotp : reauthenticateRecovery
      const confirmed = method === 'webauthn' ? await reauthenticateWebAuthn() : await authenticate(proof.trim())
      if (confirmed.status !== 200) {
        setError(confirmed.errorMessage ?? 'Identity confirmation failed.')
        return
      }
      verified = true
      const result = await generateRecoveryCodes()
      if (result.status !== 200) {
        setError(result.errorCode === 'verified_email_required'
          ? 'Verify your email address before generating recovery codes.'
          : result.errorMessage ?? 'Recovery codes could not be generated. Try again.')
        return
      }
      if (!Array.isArray(result.data.codes) || !result.data.codes.every((item) => typeof item === 'string') || result.data.codes.length === 0) {
        setError('The service returned an unreadable response. Sign in and generate new codes.')
        return
      }
      setConfirming(false)
      setCodes(result.data.codes as string[])
      onVisibilityChange(true)
    } catch (cause) {
      setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The request could not be completed. Sign in and check your recovery codes before trying again.')
    } finally {
      setBusy(false)
    }
  }

  if (!available && !error) return null
  if (codes.length > 0) return (
    <section aria-labelledby="recovery-codes-heading">
      <h3 id="recovery-codes-heading">Save your recovery codes</h3>
      <p>Store these codes somewhere safe. Each code works once. They will not be shown again after you leave this screen.</p>
      <ul>{codes.map((code) => <li key={code}><code>{code}</code></li>)}</ul>
      <button type="button" onClick={() => { setCodes([]); onVisibilityChange(false); void onSaved() }}>I saved my codes</button>
    </section>
  )

  return (
    <section aria-labelledby="recovery-codes-heading">
      <h3 id="recovery-codes-heading">Recovery codes</h3>
      {error && !confirming && <p role="alert">{error}</p>}
      {available && <>
        {locked ? <p role="status">Recovery codes are unavailable after too many attempts. Contact an administrator for help restoring access.</p> : remaining === 0 ? (
          <p>You have no unused recovery codes. Generate codes to help regain access if you lose your authenticator.</p>
        ) : (
          <>
            <p>Recovery codes are set up.</p>
            {remaining !== null && remaining <= 2 && <p role="status">Only a few unused recovery codes remain. Consider replacing them.</p>}
          </>
        )}
        {!locked && <><p>Generating codes signs you out and invalidates any previously generated codes.</p>
        <button type="button" disabled={busy} onClick={() => { setError(''); setConfirming(true) }}>{remaining ? 'Replace recovery codes' : 'Generate recovery codes'}</button></>}
        {confirming && <Dialog labelledBy="recovery-verification-heading" busy={busy} onCancel={() => { setConfirming(false); setError('') }}>
          <SecurityConfirmationForm busy={busy} error={error} headingId="recovery-verification-heading"
            description="Verify your identity to generate recovery codes. Using an existing recovery code consumes it. No new codes are generated until you continue."
            submitLabel={`Verify and ${remaining ? 'replace' : 'generate'} codes`}
            onConfirm={(method, proof) => { void generate(method, proof) }} onCancel={() => { setConfirming(false); setError('') }} />
        </Dialog>}
      </>}
    </section>
  )
}
