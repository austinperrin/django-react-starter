import { useState, type FormEvent } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { Dialog } from '../../components/Dialog'
import { activateTotp, getTotpSetup, reauthenticatePassword, reauthenticateRecovery, reauthenticateWebAuthn, webAuthnError } from './api'

type Props = { onComplete: () => Promise<void>; onCancel?: () => void; hasMethods?: boolean }

export function TotpSetup({ onComplete, onCancel, hasMethods = false }: Props) {
  const [method, setMethod] = useState(hasMethods ? 'webauthn' : 'password')
  const [proofValue, setProofValue] = useState('')
  const [code, setCode] = useState('')
  const [secret, setSecret] = useState('')
  const [totpUrl, setTotpUrl] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function begin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const proof = method === 'webauthn' ? await reauthenticateWebAuthn() :
        await (method === 'recovery' ? reauthenticateRecovery(proofValue.trim()) : reauthenticatePassword(proofValue))
      if (proof.status !== 200) {
        setError(proof.errorMessage ?? 'Identity confirmation failed.')
        return
      }
      const setup = await getTotpSetup()
      if (setup.status !== 404 || !setup.secret) {
        setError('Authenticator setup could not be started. A security method may already be enrolled.')
        return
      }
      setSecret(setup.secret)
      setTotpUrl(setup.totpUrl ?? '')
    } catch (cause) {
      setError(method === 'webauthn' ? webAuthnError(cause) : 'The account service is unavailable. Try again.')
    } finally {
      setProofValue('')
      setBusy(false)
    }
  }

  async function finish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    let activated = false
    try {
      const result = await activateTotp(code.trim())
      if (result.status !== 200) {
        setSecret(''); setTotpUrl('')
        setError(result.status === 401
          ? 'Setup expired. Confirm your identity to start again.'
          : 'The authenticator code could not be verified. Confirm your identity to start again.')
        return
      }
      activated = true
      setSecret('')
      setTotpUrl('')
      await onComplete()
    } catch {
      setSecret(''); setTotpUrl('')
      setError(activated ? 'Authenticator enabled. Sign in again to continue.' :
        'The account service is unavailable. Sign in again and check your security methods before retrying.')
    } finally {
      setCode('')
      setBusy(false)
    }
  }

  const content = (
    <section aria-labelledby="totp-setup-heading">
      <h2 id="totp-setup-heading">Set up an authenticator</h2>
      {error && <p role="alert">{error}</p>}
      {!secret ? (
        <form onSubmit={begin}>
          <p>Confirm your identity to set up an authenticator. After enabling it, you will sign in again.</p>
          {hasMethods && <><label htmlFor="setup-method">Confirmation method</label>
          <select id="setup-method" value={method} onChange={(event) => { setMethod(event.target.value); setProofValue(''); setError('') }}>
            <option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option>
          </select></>}
          {method !== 'webauthn' && <><label htmlFor="setup-proof">{method === 'password' ? 'Password' : 'Recovery code'}</label>
          <input autoFocus id="setup-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required
            value={proofValue} onChange={(event) => setProofValue(event.target.value)} /></>}
          <button disabled={busy}>Continue</button>
        </form>
      ) : (
        <form onSubmit={finish}>
          {totpUrl && <>
            <p>Scan this QR code with your authenticator app.</p>
            <QRCodeSVG value={totpUrl} size={224} marginSize={4} role="img" aria-label="Authenticator setup QR code" />
          </>}
          <p>Or add an account manually using this setup key. Keep the key and QR code private.</p>
          <p><strong>Setup key:</strong> <code>{secret}</code></p>
          <label htmlFor="setup-code">Authenticator code</label>
          <input autoFocus id="setup-code" type="text" inputMode="numeric" autoComplete="one-time-code" required
            value={code} onChange={(event) => setCode(event.target.value)} />
          <button disabled={busy}>Verify and enable</button>
        </form>
      )}
      {onCancel && <button type="button" disabled={busy} onClick={onCancel}>Cancel</button>}
    </section>
  )
  return onCancel ? <Dialog labelledBy="totp-setup-heading" busy={busy} onCancel={onCancel}>{content}</Dialog> : content
}
