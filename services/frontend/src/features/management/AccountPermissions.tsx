import { useEffect, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, getAccountPermissions, getPermissions, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError, setAccountPermissions } from '../auth/api'

type Props = { accountId: string; email: string; onDenied: () => void; onClose: () => void; onSaved: () => void }
type Permission = { id: number; name: string; app: string; code: string }

export function AccountPermissions({ accountId, email, onDenied, onClose, onSaved }: Props) {
  const [original, setOriginal] = useState<number[] | null>(null)
  const [permissions, setPermissions] = useState<Permission[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [query, setQuery] = useState('')
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [reviewing, setReviewing] = useState(false)
  const [stale, setStale] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      const direct = await getAccountPermissions(accountId)
      if (!active) return
      if (direct.status === 401 || direct.status === 403) { onDenied(); return }
      if (direct.status !== 200 || !Array.isArray(direct.data.permission_ids) ||
          !direct.data.permission_ids.every((id: unknown) => Number.isSafeInteger(id) && (id as number) > 0)) throw new Error('Invalid permissions')
      const assigned = direct.data.permission_ids as number[]
      const items: Permission[] = []
      let offset = 0
      for (;;) {
        const page = await getPermissions(offset)
        if (!active) return
        if (page.status === 401 || page.status === 403) { onDenied(); return }
        if (page.status !== 200 || !Array.isArray(page.data.permissions)) throw new Error('Invalid permissions')
        for (const value of page.data.permissions) {
          if (!value || typeof value !== 'object') throw new Error('Invalid permission')
          const item = value as Record<string, unknown>
          if (!Number.isSafeInteger(item.id) || typeof item.name !== 'string' || typeof item.app_label !== 'string' || typeof item.codename !== 'string') throw new Error('Invalid permission')
          items.push({ id: item.id as number, name: item.name, app: item.app_label, code: item.codename })
        }
        if (page.data.next_offset === null) break
        const next = page.data.next_offset
        if (typeof next !== 'number' || !Number.isSafeInteger(next) || next <= offset) throw new Error('Invalid pagination')
        offset = next
      }
      if (assigned.some((id) => !items.some((item) => item.id === id))) throw new Error('Permissions changed')
      setOriginal(assigned); setPermissions(items); setSelected(assigned)
    }
    load().catch(() => { if (active) setError('Permissions could not be loaded. Close and try again.') })
    return () => { active = false }
  }, [accountId, onDenied])

  async function savePermissions() {
    if (!original) return
    const result = await setAccountPermissions(accountId, selected, original)
    if (result.status === 401) { setReviewing(false); setConfirming(true); return }
    if (result.status === 403) { onDenied(); return }
    setConfirming(false)
    if (result.errorCode === 'stale_permissions' || result.status === 404) {
      setReviewing(false); setStale(true); setError('This user or their directly assigned permissions changed. Close and reopen it before saving.'); return
    }
    if (result.status !== 200) { setError('Permissions could not be updated. Review your selection and try again.'); return }
    onSaved()
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || stale || selected.length > 200) return
    setError(''); setReviewing(true)
  }

  async function approve(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError('')
    try { await savePermissions() } catch { setError('The account service is unavailable. Check the account before trying again.') }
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
      await savePermissions()
    } catch (cause) { setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The account service is unavailable. Check the account before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  const unchanged = original !== null && selected.length === original.length &&
    selected.every((id) => original.includes(id))
  const added = permissions.filter((item) => selected.includes(item.id) && !original?.includes(item.id))
  const removed = permissions.filter((item) => original?.includes(item.id) && !selected.includes(item.id))
  const visible = permissions.filter((item) => `${item.name} ${item.app} ${item.code}`.toLowerCase().includes(query.trim().toLowerCase()))
  return <Dialog labelledBy="edit-direct-permissions-heading" busy={busy} onCancel={onClose}><section aria-labelledby="edit-direct-permissions-heading">
    <h2 id="edit-direct-permissions-heading">User permissions: {email}</h2>
    {error && <p role="alert">{error}</p>}
    {!original && !error && <p role="status">Loading permissions…</p>}
    {original && !confirming && !reviewing && <form onSubmit={save}>
      <p>These permissions are assigned directly to this user. Permissions inherited from roles are not shown here and are not changed. A permission only controls features that enforce it.</p>
      <label htmlFor="permission-search">Find a permission</label>
      <input id="permission-search" autoFocus value={query} disabled={busy || stale} onChange={(event) => setQuery(event.target.value)} />
      <p>{selected.length} selected. Up to 200 permissions can be assigned.</p>
      <fieldset disabled={busy || stale}>
        <legend>Permissions</legend>
        {visible.length ? visible.map((permission) => <label key={permission.id} className="role-choice">
          <input type="checkbox" checked={selected.includes(permission.id)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, permission.id] : current.filter((id) => id !== permission.id))} />
          {permission.name} ({permission.app}.{permission.code})
        </label>) : <p>No permissions match your search.</p>}
      </fieldset>
      {selected.length > 200 && <p role="alert">Select no more than 200 permissions before saving.</p>}
      <button type="submit" disabled={busy || stale || unchanged || selected.length > 200}>Review changes</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {reviewing && <form onSubmit={approve}>
      <h3 tabIndex={-1} autoFocus>Review permission changes</h3>
      {added.length > 0 && <><p>Permissions to add:</p><ul>{added.map((item) => <li key={item.id}>{item.name} ({item.app}.{item.code})</li>)}</ul></>}
      {removed.length > 0 && <><p>Permissions to remove:</p><ul>{removed.map((item) => <li key={item.id}>{item.name} ({item.app}.{item.code})</li>)}</ul></>}
      <p>Saving signs out this account. Role-based permissions are not changed.</p>
      <p>No changes are saved until you confirm.</p>
      <button type="submit" disabled={busy}>Confirm and save changes</button>
      <button type="button" disabled={busy} onClick={() => { setReviewing(false); setError('') }}>Back to editing</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {confirming && <form onSubmit={confirm}>
      <h3>Additional verification needed</h3>
      <p>Verify your identity to save these permissions. Your changes have not been saved yet. Verification authorizes grant management in this session for one hour.</p>
      <label htmlFor="permissions-method">Confirmation method</label>
      <select id="permissions-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}><option value="totp">Authenticator code</option><option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option><option value="password">Password</option></select>
      {method !== 'webauthn' && <><label htmlFor="permissions-proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="permissions-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and save changes</button>
      <button type="button" disabled={busy} onClick={() => { setConfirming(false); setReviewing(true); setProof(''); setError('') }}>Back to review</button>
      <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
    </form>}
    {!original && <button type="button" disabled={busy} onClick={onClose}>Close</button>}
  </section></Dialog>
}
