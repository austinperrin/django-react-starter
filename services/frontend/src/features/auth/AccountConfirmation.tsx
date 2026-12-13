import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { loadConfirmationMethods, type ConfirmationMethod } from './confirmationMethods'

type Props = {
  busy: boolean
  error: string
  onCancel: () => void
  onConfirm: (method: ConfirmationMethod, proof: string) => void
}

export function AccountConfirmation({ busy, error, onCancel, onConfirm }: Props) {
  const [options, setOptions] = useState<ConfirmationMethod[] | null>(null)
  const [method, setMethod] = useState<ConfirmationMethod>('password')
  const [proof, setProof] = useState('')
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    let active = true
    loadConfirmationMethods().then((available) => {
      if (!active) return
      setOptions(available)
      if (available[0]) setMethod(available[0])
    }).catch(() => { if (active) setLoadError('Confirmation methods could not be loaded. Close this dialog and try again.') })
    return () => { active = false }
  }, [])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!busy && options?.includes(method)) onConfirm(method, proof)
    setProof('')
  }

  return <Dialog labelledBy="account-verification-heading" busy={busy} onCancel={onCancel}><form onSubmit={submit}>
    <h3 id="account-verification-heading">Additional verification needed</h3>
    <p>Verify your identity to continue. Your change has not been saved yet.</p>
    {error && <p role="alert">{error}</p>}
    {loadError && <p role="alert">{loadError}</p>}
    {!options && !loadError && <p role="status">Loading confirmation methods…</p>}
    {options?.length === 0 && <p>No usable confirmation method is available. Contact an administrator for account recovery.</p>}
    {options && options.length > 0 && <>
      <label htmlFor="proof-type">Confirmation method</label>
      <select id="proof-type" value={method} disabled={busy} onChange={(event) => { setMethod(event.target.value as ConfirmationMethod); setProof('') }}>
        {options.includes('password') && <option value="password">Password</option>}
        {options.includes('totp') && <option value="totp">Authenticator code</option>}
        {options.includes('webauthn') && <option value="webauthn">Security key or passkey</option>}
        {options.includes('recovery') && <option value="recovery">Recovery code</option>}
      </select>
      {method !== 'webauthn' && <><label htmlFor="proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and continue</button>
    </>}
    <button type="button" disabled={busy} onClick={onCancel}>Cancel</button>
  </form></Dialog>
}
