import { useEffect, useState, type FormEvent } from 'react'
import { RoleEditor } from './RoleEditor'
import { RoleDelete } from './RoleDelete'
import { RolePermissions } from './RolePermissions'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, createRole, getPermissions, getRole, getRolePage, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError } from '../auth/api'

type Role = { id: number; name: string; isDefault: boolean; requiresMfa: boolean; permissionCount: number }
type Props = { currentUserId: string; onAccessDenied: () => void; refreshSession: () => Promise<void> }

function readRoles(value: unknown): Role[] {
  if (!Array.isArray(value)) throw new Error('Invalid role list')
  return value.map((item: unknown) => {
    if (!item || typeof item !== 'object') throw new Error('Invalid role')
    const row = item as Record<string, unknown>
    if (!Number.isSafeInteger(row.id) || typeof row.name !== 'string' ||
        typeof row.is_default !== 'boolean' || typeof row.requires_mfa !== 'boolean' ||
        !Array.isArray(row.permission_ids)) throw new Error('Invalid role')
    return { id: row.id as number, name: row.name, isDefault: row.is_default,
      requiresMfa: row.requires_mfa, permissionCount: row.permission_ids.length }
  })
}

export function RoleManagement({ currentUserId, onAccessDenied, refreshSession }: Props) {
  const [roles, setRoles] = useState<Role[]>([])
  const [nextId, setNextId] = useState<number | null>(null)
  const [loaded, setLoaded] = useState(false)
  const [name, setName] = useState('')
  const [requiresMfa, setRequiresMfa] = useState(false)
  const [busy, setBusy] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [method, setMethod] = useState('totp')
  const [proof, setProof] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [details, setDetails] = useState<{ name: string; permissions: string[] } | null>(null)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [deletingId, setDeletingId] = useState<number | null>(null)
  const [permissionsId, setPermissionsId] = useState<number | null>(null)

  useEffect(() => {
    let active = true
    getRolePage().then((result) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) { onAccessDenied(); return }
      if (result.status !== 200) throw new Error('Roles unavailable')
      setRoles(readRoles(result.data.roles))
      setNextId(typeof result.data.next_id === 'number' ? result.data.next_id : null)
      setLoaded(true)
    }).catch(() => { if (active) setError('Roles could not be loaded. Try again later.') })
    return () => { active = false }
  }, [onAccessDenied])

  async function reload(afterId = 0) {
    const result = await getRolePage(afterId)
    if (result.status === 401 || result.status === 403) { onAccessDenied(); return }
    if (result.status !== 200) throw new Error('Roles unavailable')
    const rows = readRoles(result.data.roles)
    setRoles((current) => afterId ? [...current, ...rows] : rows)
    setLoaded(true)
    setNextId(typeof result.data.next_id === 'number' ? result.data.next_id : null)
  }

  async function inspectRole(id: number) {
    if (busy) return
    setBusy(true); setError(''); setDetails(null)
    try {
      const role = await getRole(id)
      if (role.status === 401 || role.status === 403) { onAccessDenied(); return }
      if (role.status === 404) { setError('This role is no longer available. Reload the list.'); return }
      if (role.status !== 200 || typeof role.data.name !== 'string' || !Array.isArray(role.data.permission_ids) ||
          !role.data.permission_ids.every((value: unknown) => Number.isSafeInteger(value))) throw new Error('Invalid role')
      const wanted = new Set<number>(role.data.permission_ids)
      const permissions: string[] = []
      let offset = 0
      while (wanted.size) {
        const page = await getPermissions(offset)
        if (page.status === 401 || page.status === 403) { onAccessDenied(); return }
        if (page.status !== 200 || !Array.isArray(page.data.permissions)) throw new Error('Permissions unavailable')
        for (const value of page.data.permissions) {
          if (!value || typeof value !== 'object') throw new Error('Invalid permission')
          const item = value as Record<string, unknown>
          if (!Number.isSafeInteger(item.id) || typeof item.name !== 'string' || typeof item.app_label !== 'string' || typeof item.codename !== 'string') throw new Error('Invalid permission')
          if (wanted.delete(item.id as number)) permissions.push(`${item.name} (${item.app_label}.${item.codename})`)
        }
        if (page.data.next_offset === null) break
        const next = page.data.next_offset
        if (typeof next !== 'number' || !Number.isSafeInteger(next) || next <= offset) throw new Error('Invalid pagination')
        offset = next
      }
      if (wanted.size) throw new Error('Permissions changed')
      setDetails({ name: role.data.name, permissions: permissions.sort((a, b) => a.localeCompare(b)) })
    } catch { setError('Role permissions could not be loaded. Try again.') }
    finally { setBusy(false) }
  }

  async function submitRole() {
    const result = await createRole(name.trim(), requiresMfa)
    if (result.status === 403) { onAccessDenied(); return }
    if (result.status === 401) { setConfirming(true); return }
    setConfirming(false)
    if (result.status !== 201) {
      setError(result.errorCode === 'role_unavailable' ? 'A role with that name already exists.' : 'The role could not be created. Check the name and try again.')
      return
    }
    setName(''); setRequiresMfa(false)
    setNotice('Role created. It has no permissions until they are assigned.')
    try { await reload() } catch { setError('The role was created, but the list could not be refreshed.') }
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || !name.trim()) return
    setBusy(true); setError(''); setNotice('')
    try { await submitRole() }
    catch { setError('The role service is unavailable. Check the list before trying again.') }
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
      const authorization = await authorizeGrantChanges()
      if (authorization.status === 403) { onAccessDenied(); return }
      if (authorization.status !== 200) { setError('Administrator verification could not be completed. Sign in and try again.'); return }
      await submitRole()
    } catch (cause) { setError(method === 'webauthn' && !verified ? webAuthnError(cause) : 'The role service is unavailable. Check the list before trying again.') }
    finally { setProof(''); setBusy(false) }
  }

  return <section aria-labelledby="manage-roles-heading">
    <h2 id="manage-roles-heading">Manage roles</h2>
    {error && !confirming && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    <form onSubmit={create}>
      <h3>Create a role</h3>
      <p>New roles have no permissions and can be assigned to accounts after creation.</p>
      <label htmlFor="role-name">Role name</label>
      <input id="role-name" required maxLength={150} value={name} disabled={busy || confirming} onChange={(event) => setName(event.target.value)} />
      <label className="role-choice" htmlFor="role-requires-mfa">
        <input id="role-requires-mfa" type="checkbox" checked={requiresMfa} disabled={busy || confirming} onChange={(event) => setRequiresMfa(event.target.checked)} />
        Require a security method for this role
      </label>
      <button type="submit" disabled={busy || confirming}>Create role</button>
    </form>
    {confirming && <Dialog labelledBy="create-role-verification-heading" busy={busy} onCancel={() => { setConfirming(false); setProof(''); setError('') }}><form onSubmit={confirm}>
      <h3 id="create-role-verification-heading">Additional verification needed</h3>
      <p>Verify your identity to create this role. It has not been created yet.</p>
      {error && <p role="alert">{error}</p>}
      <label htmlFor="role-confirm-method">Confirmation method</label>
      <select id="role-confirm-method" value={method} onChange={(event) => { setMethod(event.target.value); setProof('') }}>
        <option value="totp">Authenticator code</option><option value="webauthn">Security key or passkey</option><option value="recovery">Recovery code</option><option value="password">Password</option>
      </select>
      {method !== 'webauthn' && <><label htmlFor="role-confirm-proof">{method === 'password' ? 'Password' : 'Code'}</label>
      <input autoFocus id="role-confirm-proof" type={method === 'password' ? 'password' : 'text'} autoComplete={method === 'password' ? 'current-password' : 'one-time-code'} required value={proof} onChange={(event) => setProof(event.target.value)} /></>}
      <button type="submit" disabled={busy}>Verify and create role</button>
      <button type="button" disabled={busy} onClick={() => { setConfirming(false); setProof(''); setError('') }}>Cancel</button>
    </form></Dialog>}
    <h3 id="roles-table-heading">Roles</h3>
    <p>Role names do not grant permissions by themselves. The System Administrator role does not grant superuser access.</p>
    {!loaded && !error && <p role="status">Loading roles…</p>}
    {loaded && (roles.length === 0 ? <p>No roles are available.</p> : <div className="account-table-scroll" role="region" aria-labelledby="roles-table-heading" tabIndex={0}>
      <table className="account-table" aria-labelledby="roles-table-heading"><thead><tr><th scope="col">Name</th><th scope="col">Security method</th><th scope="col">Permissions</th><th scope="col">Default</th><th scope="col">Actions</th></tr></thead>
        <tbody>{roles.map((role) => <tr key={role.id}><th scope="row">{role.name}</th><td>{role.requiresMfa ? 'Required' : 'Optional'}</td><td>{role.permissionCount}</td><td>{role.isDefault ? 'Yes' : 'No'}</td><td><div className="account-actions"><button type="button" disabled={busy} aria-label={`View role permissions for ${role.name}`} onClick={() => void inspectRole(role.id)}>View role permissions</button><button type="button" disabled={busy} aria-label={`Edit role permissions for ${role.name}`} onClick={() => { setError(''); setNotice(''); setPermissionsId(role.id) }}>Edit role permissions</button><button type="button" disabled={busy} aria-label={`Edit ${role.name}`} onClick={() => { setDetails(null); setError(''); setNotice(''); setEditingId(role.id) }}>Edit role</button>{!role.isDefault && <button type="button" disabled={busy} aria-label={`Delete ${role.name}`} onClick={() => { setError(''); setNotice(''); setDeletingId(role.id) }}>Delete role</button>}</div></td></tr>)}</tbody>
      </table></div>)}
    {permissionsId !== null && <RolePermissions key={permissionsId} roleId={permissionsId} currentUserId={currentUserId} onDenied={onAccessDenied}
      onClose={() => setPermissionsId(null)}
      onSaved={() => { setPermissionsId(null); setNotice('Role permissions updated.'); void refreshSession().then(() => reload()).catch(() => setError('Permissions were updated, but the account or role list could not be refreshed.')) }} />}
    {deletingId !== null && <RoleDelete key={deletingId} roleId={deletingId} onDenied={onAccessDenied}
      onClose={() => setDeletingId(null)}
      onDeleted={() => { setDeletingId(null); setNotice('Role deleted.'); void reload().catch(() => setError('The role was deleted, but the list could not be refreshed.')) }} />}
    {editingId !== null && <RoleEditor key={editingId} roleId={editingId} onDenied={onAccessDenied}
      onClose={() => setEditingId(null)}
      onSaved={() => { setEditingId(null); setNotice('Role updated.'); void reload().catch(() => setError('The role was updated, but the list could not be refreshed.')) }} />}
    {details && <Dialog labelledBy="role-permissions-heading" onCancel={() => setDetails(null)}><section aria-labelledby="role-permissions-heading">
      <h3 id="role-permissions-heading">Role permissions: {details.name}</h3>
      {details.permissions.length ? <ul>{details.permissions.map((permission) => <li key={permission}>{permission}</li>)}</ul> : <p>This role has no permissions.</p>}
      <button type="button" autoFocus onClick={() => setDetails(null)}>Close</button>
    </section></Dialog>}
    {nextId !== null && <button type="button" disabled={busy} onClick={() => { setBusy(true); void reload(nextId).catch(() => setError('More roles could not be loaded.')).finally(() => setBusy(false)) }}>Load more</button>}
  </section>
}
