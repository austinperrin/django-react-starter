import { useState, type FormEvent } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { Dialog } from '../../components/Dialog'
import { activateTotp, getTotpSetup, reauthenticatePassword } from './api'

type Props = { onComplete: () => Promise<void>; onCancel?: () => void }

export function TotpSetup({ onComplete, onCancel }: Props) {
  const [password, setPassword] = useState('')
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
      const proof = await reauthenticatePassword(password)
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
    } catch {
      setError('The account service is unavailable. Try again.')
    } finally {
      setPassword('')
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
          ? 'Setup expired. Confirm your password to start again.'
          : 'The authenticator code could not be verified. Confirm your password to start again.')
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
          <p>Confirm your password to begin setting up your first security method. After enabling it, you will sign in again.</p>
          <label htmlFor="setup-password">Password</label>
          <input autoFocus id="setup-password" type="password" autoComplete="current-password" required
            value={password} onChange={(event) => setPassword(event.target.value)} />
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
