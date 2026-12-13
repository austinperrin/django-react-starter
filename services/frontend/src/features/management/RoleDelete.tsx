import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, deleteRole, getRole, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError } from '../auth/api'

type Props = { roleId: number; onDenied: () => void; onClose: () => void; onDeleted: () => void }
type Role = { name: string; requires_mfa: boolean; permission_ids: number[] }

export function RoleDelete({ roleId, onDenied, onClose, onDeleted }: Props) {
  const [role, setRole] = useState<Role | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [stale, setStale] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getRole(roleId).then((result) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) { onDenied(); return }
      if (result.status !== 200 || typeof result.data.name !== 'string' ||
          typeof result.data.requires_mfa !== 'boolean' || !Array.isArray(result.data.permission_ids) ||
          !result.data.permission_ids.every((id: unknown) => Number.isSafeInteger(id) && (id as number) > 0)) throw new Error('Role unavailable')
      setRole({ name: result.data.name, requires_mfa: result.data.requires_mfa, permission_ids: result.data.permission_ids as number[] })
    }).catch(() => { if (active) setError('This role could not be loaded. Close and try again.') })
    return () => { active = false }
  }, [roleId, onDenied])

  async function remove() {
    if (!role) return
    const result = await deleteRole(roleId, role)
    if (result.status === 401) { setConfirming(true); return }
    if (result.status === 403) { onDenied(); return }
    setConfirming(false)
    if (result.errorCode === 'stale_role' || result.status === 404) {
      setStale(true); setError('This role changed or was removed. Close and reopen it before deleting.'); return
    }
    if (result.errorCode === 'role_in_use') {
      setError('The default role and roles assigned to accounts cannot be deleted.'); return
    }
    if (result.status !== 200) { setError('The role could not be deleted. Try again.'); return }
    onDeleted()
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || stale) return
    setBusy(true); setError('')
    try { await remove() } catch { setError('The role service is unavailable. Check the role before trying again.') }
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
      await remove()
    } catch (cause) { setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The role service is unavailable. Check the role before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  return <Dialog labelledBy="delete-role-heading" busy={busy} onCancel={onClose}><section aria-labelledby="delete-role-heading">
    <h2 id="delete-role-heading">Delete role{role ? `: ${role.name}` : ''}</h2>
    {error && <p role="alert">{error}</p>}
    {!role && !error && <p role="status">Loading role…</p>}
    {role && !confirming && <form onSubmit={submit}>
      <p>Deleting this role also removes its {role.permission_ids.length} permission assignments. Default roles and roles assigned to accounts cannot be deleted.</p>
      <button type="submit" disabled={busy || stale}>Delete role</button>
      <button type="button" autoFocus disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {confirming && <form onSubmit={confirm}>
      <h3>Additional verification needed</h3>
      <p>Verify your identity to delete this role. It has not been deleted yet.</p>
      <label htmlFor="delete-role-method">Confirmation method</label>
      <select id="delete-role-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}><option value="totp">Authenticator code</option><option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option><option value="password">Password</option></select>
      {method !== 'webauthn' && <><label htmlFor="delete-role-proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="delete-role-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and delete role</button>
      <button type="button" disabled={busy} onClick={() => { setConfirming(false); setProof(''); setError('') }}>Back to deletion</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {!role && <button type="button" disabled={busy} onClick={onClose}>Close</button>}
  </section></Dialog>
}
