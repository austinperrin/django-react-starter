import { useEffect, useState, type FormEvent } from 'react'
import { factorConfirmationMethods, loadConfirmationMethods, type ConfirmationMethod } from './confirmationMethods'

type Props = {
  busy: boolean
  description: string
  submitLabel: string
  preferred?: ConfirmationMethod
  allowPassword?: boolean
  headingId?: string
  error?: string
  onConfirm: (method: ConfirmationMethod, proof: string) => void
  onBack?: () => void
  backLabel?: string
  onCancel: () => void
}

export function SecurityConfirmationForm({ busy, description, submitLabel, preferred, allowPassword = false, headingId, error, onConfirm, onBack, backLabel, onCancel }: Props) {
  const [options, setOptions] = useState<ConfirmationMethod[] | null>(null)
  const [method, setMethod] = useState<ConfirmationMethod>('totp')
  const [proof, setProof] = useState('')
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    let active = true
    loadConfirmationMethods().then((available) => {
      if (!active) return
      const factors = allowPassword ? available : factorConfirmationMethods(available)
      setOptions(factors)
      if (preferred && factors.includes(preferred)) setMethod(preferred)
      else if (factors[0]) setMethod(factors[0])
    }).catch(() => { if (active) setLoadError('Confirmation methods could not be loaded. Close this dialog and try again.') })
    return () => { active = false }
  }, [allowPassword, preferred])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!busy && options?.includes(method)) onConfirm(method, proof)
    setProof('')
  }

  return <form onSubmit={submit}>
    <h3 id={headingId}>Additional verification needed</h3>
    <p>{description}</p>
    {error && <p role="alert">{error}</p>}
    {loadError && <p role="alert">{loadError}</p>}
    {!options && !loadError && <p role="status">Loading confirmation methods…</p>}
    {options?.length === 0 && <p>No usable confirmation method is available. Contact an administrator for account recovery.</p>}
    {options && options.length > 0 && <>
      <label htmlFor="security-confirmation-method">Confirmation method</label>
      <select id="security-confirmation-method" value={method} disabled={busy} onChange={(event) => { setMethod(event.target.value as ConfirmationMethod); setProof('') }}>
        {options.includes('password') && <option value="password">Password</option>}
        {options.includes('totp') && <option value="totp">Authenticator code</option>}
        {options.includes('webauthn') && <option value="webauthn">Security key or passkey</option>}
        {options.includes('recovery') && <option value="recovery">Recovery code</option>}
      </select>
      {method !== 'webauthn' && <><label htmlFor="security-confirmation-proof">{method === 'password' ? 'Password' : method === 'totp' ? 'Authenticator code' : 'Recovery code'}</label>
      <input autoFocus id="security-confirmation-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>{submitLabel}</button>
    </>}
    {onBack && <button type="button" disabled={busy} onClick={onBack}>{backLabel ?? 'Back to review'}</button>}
    <button type="button" disabled={busy} onClick={onCancel}>Cancel</button>
  </form>
}
