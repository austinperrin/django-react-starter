import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { generateRecoveryCodes, getRecoveryCodes, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError } from './api'

type Props = { onSaved: () => Promise<void>; onVisibilityChange: (visible: boolean) => void }

export function RecoveryCodes({ onSaved, onVisibilityChange }: Props) {
  const [remaining, setRemaining] = useState<number | null>(null)
  const [available, setAvailable] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [codes, setCodes] = useState<string[]>([])
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getRecoveryCodes().then((result) => {
      if (!active) return
      if (result.status === 200 && typeof result.data.remaining === 'number') {
        setAvailable(true)
        setRemaining(result.data.remaining)
      } else if (result.status !== 409) {
        setError('Recovery code status could not be loaded. Sign in again if your session has expired.')
      }
    }).catch(() => { if (active) setError('Recovery code status could not be loaded.') })
    return () => { active = false }
  }, [])

  async function generate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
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
      setProof('')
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
        {remaining === 0 ? (
          <p>You have no unused recovery codes. Generate codes to help regain access if you lose your authenticator.</p>
        ) : (
          <>
            <p>Recovery codes are set up.</p>
            {remaining !== null && remaining <= 2 && <p role="status">Only a few unused recovery codes remain. Consider replacing them.</p>}
          </>
        )}
        <p>Generating codes signs you out and invalidates any previously generated codes.</p>
        <button type="button" disabled={busy} onClick={() => { setError(''); setConfirming(true) }}>{remaining ? 'Replace recovery codes' : 'Generate recovery codes'}</button>
        {confirming && <Dialog labelledBy="recovery-verification-heading" busy={busy} onCancel={() => { setConfirming(false); setProof(''); setError('') }}><form onSubmit={generate}>
          <h3 id="recovery-verification-heading">Additional verification needed</h3>
          <p>Verify your identity to generate recovery codes. Using an existing recovery code consumes it. No new codes are generated until you continue.</p>
          {error && <p role="alert">{error}</p>}
          <label htmlFor="recovery-proof-method">Confirmation method</label>
          <select id="recovery-proof-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}>
            <option value="totp">Authenticator code</option>
            <option value="webauthn">Security key or passkey</option>
            {remaining !== null && remaining > 0 && <option value="recovery">Existing recovery code</option>}
          </select>
          {method !== 'webauthn' && <><label htmlFor="recovery-proof">{method === 'totp' ? 'Authenticator code' : 'Existing recovery code'}</label>
          <input autoFocus id="recovery-proof" type="text" autoComplete="one-time-code" required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
          <button disabled={busy}>Verify and {remaining ? 'replace' : 'generate'} codes</button>
          <button type="button" disabled={busy} onClick={() => { setConfirming(false); setProof(''); setError('') }}>Cancel</button>
        </form></Dialog>}
      </>}
    </section>
  )
}
