import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, getRole, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError, updateRole } from '../auth/api'

type Props = { roleId: number; onDenied: () => void; onClose: () => void; onSaved: () => void }
type Original = { name: string; requires_mfa: boolean }

export function RoleEditor({ roleId, onDenied, onClose, onSaved }: Props) {
  const [original, setOriginal] = useState<Original | null>(null)
  const [name, setName] = useState('')
  const [requiresMfa, setRequiresMfa] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [stale, setStale] = useState(false)

  useEffect(() => {
    let active = true
    getRole(roleId).then((result) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) { onDenied(); return }
      if (result.status !== 200 || typeof result.data.name !== 'string' || typeof result.data.requires_mfa !== 'boolean') throw new Error('Role unavailable')
      setOriginal({ name: result.data.name, requires_mfa: result.data.requires_mfa })
      setName(result.data.name); setRequiresMfa(result.data.requires_mfa)
    }).catch(() => { if (active) setError('This role could not be loaded. Return to roles and try again.') })
    return () => { active = false }
  }, [roleId, onDenied])

  async function saveRole() {
    if (!original) return
    const result = await updateRole(roleId, name.trim(), requiresMfa, original)
    if (result.status === 401) { setConfirming(true); return }
    if (result.status === 403) { onDenied(); return }
    setConfirming(false)
    if (result.errorCode === 'stale_role' || result.status === 404) {
      setStale(true); setError('This role changed or was removed. Cancel and reopen it before saving.'); return
    }
    if (result.errorCode === 'role_unavailable') { setError('A role with that name already exists.'); return }
    if (result.status !== 200) { setError('The role could not be updated. Try again.'); return }
    onSaved()
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !name.trim() || stale) return
    if (!window.confirm('Saving signs out accounts assigned to this role. If you are assigned to it, you will need to sign in again after saving. Continue?')) return
    setBusy(true); setError('')
    try { await saveRole() } catch { setError('The role service is unavailable. Check the role before trying again.') }
    finally { setBusy(false) }
  }

  async function confirm(event: FormEvent<HTMLFormElement>) {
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
      if (authorized.status !== 200) { setError('Administrator verification could not be completed. Sign in and try again.'); return }
      await saveRole()
    } catch (cause) { setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The role service is unavailable. Check the role before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  return <Dialog labelledBy="edit-role-heading" busy={busy} onCancel={onClose}><section aria-labelledby="edit-role-heading">
    <h2 id="edit-role-heading">Edit role{original ? `: ${original.name}` : ''}</h2>
    {error && <p role="alert">{error}</p>}
    {!original && !error && <p role="status">Loading role…</p>}
    {original && !confirming && <form onSubmit={save}>
      <label htmlFor="edit-role-name">Role name</label>
      <input id="edit-role-name" autoFocus maxLength={150} required value={name} disabled={busy || confirming || stale} onChange={(event) => setName(event.target.value)} />
      <label className="role-choice" htmlFor="edit-role-mfa"><input id="edit-role-mfa" type="checkbox" checked={requiresMfa} disabled={busy || confirming || stale} onChange={(event) => setRequiresMfa(event.target.checked)} />Require a security method for this role</label>
      <button type="submit" disabled={busy || stale}>Save changes</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {confirming && <form onSubmit={confirm}>
      <h3>Additional verification needed</h3>
      <p>Verify your identity to save this role. Your changes have not been saved yet.</p>
      <label htmlFor="edit-role-method">Confirmation method</label>
      <select id="edit-role-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}><option value="totp">Authenticator code</option><option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option><option value="password">Password</option></select>
      {method !== 'webauthn' && <><label htmlFor="edit-role-proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="edit-role-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and save role</button>
      <button type="button" disabled={busy} onClick={() => { setConfirming(false); setProof(''); setError('') }}>Back to editing</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {!original && <button type="button" disabled={busy} onClick={onClose}>Back to roles</button>}
  </section></Dialog>
}
