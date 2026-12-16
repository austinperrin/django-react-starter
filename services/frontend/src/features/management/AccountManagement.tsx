import { useCallback, useEffect, useState, type FormEvent, type MouseEvent } from 'react'
import { createManagedAccount, getManagedAccounts, getRolePage, updateManagedAccount } from '../auth/api'
import { AccountRoles } from './AccountRoles'
import { Dialog } from '../../components/Dialog'
import { SuperuserAccess } from './SuperuserAccess'
import { AccountPermissions } from './AccountPermissions'

type ManagedAccount = { id: string; email: string | null; username: string | null; state: string }
type Props = { currentUserId: string; onAccessDenied: () => void }

function readAccounts(value: unknown): ManagedAccount[] {
  if (!Array.isArray(value)) throw new Error('Invalid account list')
  return value.map((item: unknown) => {
    if (!item || typeof item !== 'object') throw new Error('Invalid account')
    const row = item as Record<string, unknown>
    if (typeof row.id !== 'string' || typeof row.state !== 'string') throw new Error('Invalid account')
    return {
      id: row.id,
      email: typeof row.email === 'string' ? row.email : null,
      username: typeof row.username === 'string' ? row.username : null,
      state: row.state,
    }
  })
}

function closeActions(event: MouseEvent<HTMLButtonElement>) {
  const menu = event.currentTarget.closest('details')
  const trigger = menu?.querySelector('summary')
  menu?.removeAttribute('open')
  trigger?.focus()
}

export function AccountManagement({ currentUserId, onAccessDenied }: Props) {
  const [enabled, setEnabled] = useState(false)
  const [accounts, setAccounts] = useState<ManagedAccount[]>([])
  const [nextOffset, setNextOffset] = useState<number | null>(null)
  const [email, setEmail] = useState('')
  const [username, setUsername] = useState('')
  const [selected, setSelected] = useState('')
  const [editedUsername, setEditedUsername] = useState('')
  const [canManageRoles, setCanManageRoles] = useState(false)
  const [roleAccount, setRoleAccount] = useState<ManagedAccount | null>(null)
  const [permissionsAccount, setPermissionsAccount] = useState<ManagedAccount | null>(null)
  const [superuserAccount, setSuperuserAccount] = useState<ManagedAccount | null>(null)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  const load = useCallback(async (offset = 0, append = false) => {
    const result = await getManagedAccounts(offset)
    if (result.status === 401 || result.status === 403) {
      setAccounts([]); setEnabled(false); setSelected(''); onAccessDenied()
      setError('Account management is no longer available for this session.')
      return
    }
    if (result.status !== 200) throw new Error('Account list unavailable')
    const rows = readAccounts(result.data.accounts)
    setAccounts((current) => append ? [...current, ...rows] : rows)
    setNextOffset(typeof result.data.next_offset === 'number' ? result.data.next_offset : null)
    setEnabled(true)
  }, [onAccessDenied])

  useEffect(() => {
    let active = true
    getManagedAccounts().then((result) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) { onAccessDenied(); return }
      if (result.status !== 200) throw new Error('Account list unavailable')
      setAccounts(readAccounts(result.data.accounts))
      setNextOffset(typeof result.data.next_offset === 'number' ? result.data.next_offset : null)
      setEnabled(true)
    }).catch(() => { if (active) setError('Account management could not be loaded.') })
    return () => { active = false }
  }, [onAccessDenied])

  useEffect(() => {
    let active = true
    getRolePage().then((result) => { if (active) setCanManageRoles(result.status === 200) })
      .catch(() => { if (active) setCanManageRoles(false) })
    return () => { active = false }
  }, [])

  const roleAccessDenied = useCallback(() => {
    setCanManageRoles(false)
    setRoleAccount(null)
    setError('Role management is no longer available for this session.')
  }, [])

  const permissionsAccessDenied = useCallback(() => {
    setPermissionsAccount(null)
    roleAccessDenied()
  }, [roleAccessDenied])

  const superuserAccessDenied = useCallback(() => {
    setSuperuserAccount(null)
    roleAccessDenied()
  }, [roleAccessDenied])

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await createManagedAccount(email, username)
      if (result.status === 401 || result.status === 403) { await load(); return }
      if (result.status !== 201) {
        setError(result.errorCode === 'account_unavailable' ? 'That email or username is unavailable.' : result.errorMessage ?? 'The account could not be created.')
        return
      }
      setEmail(''); setUsername('')
      setNotice('Account created. Setup instructions were sent to the email address.')
      await load()
    } catch { setError('Account management is unavailable. Try again.') }
    finally { setBusy(false) }
  }

  async function update(id: string, payload: { username: string } | { state: string }) {
    if (busy) return
    if ('state' in payload && !window.confirm(payload.state === 'suspended' ? 'Suspend this account?' : 'Restore this account?')) return
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await updateManagedAccount(id, payload)
      if (result.status === 401 || result.status === 403 || result.status === 404) {
        await load()
        setError('The action was denied or the account is no longer available. Review your access and try again.')
        return
      }
      if (result.status !== 200) {
        setError(result.errorMessage ?? 'The account could not be updated. Try again.')
        return
      }
      setSelected('')
      await load()
      setNotice('Account updated.')
    } catch { setError('Account management is unavailable. Try again.') }
    finally { setBusy(false) }
  }

  if (!enabled) return error ? <p role="alert">{error}</p> : null
  return (
    <section aria-labelledby="manage-accounts-heading">
      <h2 id="manage-accounts-heading">Manage accounts</h2>
        {error && !selected && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
        <form onSubmit={create}>
          <h3>Create an account</h3>
          <label htmlFor="managed-email">Email</label>
          <input id="managed-email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
          <label htmlFor="managed-username">Username (optional)</label>
          <input id="managed-username" maxLength={150} value={username} onChange={(event) => setUsername(event.target.value)} />
          <button disabled={busy}>Create and send setup link</button>
        </form>
        <h3 id="accounts-table-heading">Accounts</h3>
        {accounts.length === 0 ? <p>No accounts are available.</p> : (
          <div className="account-table-scroll" role="region" aria-labelledby="accounts-table-heading" tabIndex={0}>
            <table className="account-table" aria-labelledby="accounts-table-heading">
              <thead>
                <tr>
                  <th scope="col">Email</th>
                  <th scope="col">Username</th>
                  <th scope="col">Status</th>
                  <th scope="col">Actions</th>
                </tr>
              </thead>
              <tbody>
                {accounts.map((account) => (
                  <tr key={account.id}>
                    <th scope="row">{account.email ?? 'No email'}</th>
                    <td>{account.username ?? '—'}</td>
                    <td>{account.state.replaceAll('_', ' ')}</td>
                    <td>
                      <details className="account-actions-menu" name="account-actions" onKeyDown={(event) => {
                        if (event.key === 'Escape' && event.currentTarget.open) {
                          event.preventDefault()
                          event.currentTarget.open = false
                          event.currentTarget.querySelector('summary')?.focus()
                        }
                      }}>
                        <summary aria-label={`Actions for ${account.email ?? 'account'}`}>Actions</summary>
                        <div className="account-action-options">
                        <button type="button" disabled={busy} aria-label={`Edit username for ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); setError(''); setNotice(''); setSelected(account.id); setEditedUsername(account.username ?? '') }}>Edit username</button>
                        {canManageRoles && account.id !== currentUserId && <button type="button" disabled={busy} aria-label={`Manage roles for ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); setRoleAccount(account) }}>Manage roles</button>}
                        {canManageRoles && account.id !== currentUserId && <button type="button" disabled={busy} aria-label={`Manage user permissions for ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); setError(''); setNotice(''); setPermissionsAccount(account) }}>User permissions</button>}
                        {canManageRoles && account.id !== currentUserId && <button type="button" disabled={busy} aria-label={`Manage superuser access for ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); setError(''); setNotice(''); setSuperuserAccount(account) }}>Superuser access</button>}
                        {account.id !== currentUserId && account.state !== 'suspended' && <button type="button" disabled={busy} aria-label={`Suspend ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); void update(account.id, { state: 'suspended' }) }}>Suspend</button>}
                        {account.id !== currentUserId && account.state === 'suspended' && <button type="button" disabled={busy} aria-label={`Restore ${account.email ?? 'account'}`} onClick={(event) => { closeActions(event); void update(account.id, { state: 'active' }) }}>Restore</button>}
                      </div>
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {selected && <Dialog labelledBy="edit-account-heading" busy={busy} onCancel={() => { setSelected(''); setError('') }}>
          <section aria-labelledby="edit-account-heading">
            <h3 id="edit-account-heading">Edit username</h3>
            <p>{accounts.find((account) => account.id === selected)?.email ?? 'Account'}</p>
            {error && <p role="alert">{error}</p>}
            <form onSubmit={(event) => { event.preventDefault(); void update(selected, { username: editedUsername }) }}>
              <label htmlFor="managed-edit-username">Username</label>
              <input id="managed-edit-username" autoFocus maxLength={150} value={editedUsername} onChange={(event) => setEditedUsername(event.target.value)} />
              <button disabled={busy}>Save changes</button>
              <button type="button" disabled={busy} onClick={() => { setSelected(''); setError('') }}>Cancel</button>
            </form>
          </section>
        </Dialog>}
        {permissionsAccount && <AccountPermissions key={permissionsAccount.id} accountId={permissionsAccount.id} email={permissionsAccount.email ?? 'account'}
          onClose={() => setPermissionsAccount(null)} onDenied={permissionsAccessDenied}
          onSaved={() => { setPermissionsAccount(null); setNotice('User permissions updated.'); void load().catch(() => setError('Permissions were updated, but the account list could not be refreshed.')) }} />}
        {superuserAccount && <SuperuserAccess key={superuserAccount.id} accountId={superuserAccount.id} email={superuserAccount.email ?? 'account'}
          onClose={() => setSuperuserAccount(null)} onDenied={superuserAccessDenied}
          onSaved={() => { setSuperuserAccount(null); setNotice('Superuser access updated.'); void load().catch(() => setError('Access was updated, but the account list could not be refreshed.')) }} />}
        {roleAccount && <AccountRoles key={roleAccount.id} accountId={roleAccount.id} email={roleAccount.email ?? 'account'} onClose={() => setRoleAccount(null)} onDenied={roleAccessDenied} />}
        {nextOffset !== null && <button type="button" disabled={busy} onClick={() => { setBusy(true); void load(nextOffset, true).catch(() => setError('More accounts could not be loaded.')).finally(() => setBusy(false)) }}>Load more</button>}
    </section>
  )
}
