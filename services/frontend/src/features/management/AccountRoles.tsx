import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Dialog } from '../../components/Dialog'
import { authorizeGrantChanges, getAccountRoles, getRolePage, reauthenticatePassword, reauthenticateRecovery, reauthenticateTotp, reauthenticateWebAuthn, webAuthnError, setAccountRoles } from '../auth/api'

type Role = { id: number; name: string }
type Props = { accountId: string; email: string; onClose: () => void; onDenied: () => void }

function assignments(data: Record<string, unknown>): number[] {
  if (!Array.isArray(data.roles)) throw new Error('Invalid role assignments')
  return data.roles.map((value: unknown) => {
    if (!value || typeof value !== 'object') throw new Error('Invalid role assignment')
    const row = value as Record<string, unknown>
    if (!Number.isSafeInteger(row.role_id) || typeof row.enabled !== 'boolean') throw new Error('Invalid role assignment')
    return row.enabled ? row.role_id as number : null
  }).filter((id): id is number => id !== null).sort((a, b) => a - b)
}

async function allRoles(): Promise<Role[]> {
  const roles: Role[] = []
  let after = 0
  for (;;) {
    const result = await getRolePage(after)
    if (result.status === 401 || result.status === 403) throw new Error('denied')
    if (result.status !== 200 || !Array.isArray(result.data.roles)) throw new Error('Invalid roles')
    for (const value of result.data.roles) {
      if (!value || typeof value !== 'object') throw new Error('Invalid role')
      const row = value as Record<string, unknown>
      if (!Number.isSafeInteger(row.id) || typeof row.name !== 'string') throw new Error('Invalid role')
      roles.push({ id: row.id as number, name: row.name })
    }
    const next = result.data.next_id
    if (next === null) return roles
    if (typeof next !== 'number' || !Number.isSafeInteger(next) || next <= after) throw new Error('Invalid role pagination')
    after = next
  }
}

export function AccountRoles({ accountId, email, onClose, onDenied }: Props) {
  const headingRef = useRef<HTMLHeadingElement>(null)
  const [roles, setRoles] = useState<Role[] | null>(null)
  const [original, setOriginal] = useState<number[]>([])
  const [selected, setSelected] = useState<number[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [needsConfirmation, setNeedsConfirmation] = useState(false)
  const [confirmationMethod, setConfirmationMethod] = useState('totp')
  const [confirmationCode, setConfirmationCode] = useState('')

  useEffect(() => {
    headingRef.current?.focus()
    let active = true
    Promise.all([allRoles(), getAccountRoles(accountId)]).then(([available, result]) => {
      if (!active) return
      if (result.status === 401 || result.status === 403) throw new Error('denied')
      if (result.status !== 200) throw new Error('Account roles unavailable')
      const enabled = assignments(result.data)
      if (enabled.some((id) => !available.some((role) => role.id === id))) throw new Error('Role list changed')
      setRoles(available); setOriginal(enabled); setSelected(enabled)
    }).catch((reason: unknown) => {
      if (!active) return
      if (reason instanceof Error && reason.message === 'denied') onDenied()
      else setError('Roles could not be loaded. Close this panel and try again.')
    })
    return () => { active = false }
  }, [accountId, onDenied])

  async function applyRoles() {
    const latest = await getAccountRoles(accountId)
    if (latest.status === 401 || latest.status === 403) { onDenied(); return }
    if (latest.status !== 200) throw new Error('Account roles unavailable')
    if (JSON.stringify(assignments(latest.data)) !== JSON.stringify(original)) {
      setNeedsConfirmation(false)
      setError('Roles changed since this panel was opened. Close it and reload before saving.')
      return
    }
    const result = await setAccountRoles(accountId, selected, original)
    if (result.status === 403) { onDenied(); return }
    if (result.status === 401) {
      setNeedsConfirmation(true)
      return
    }
    setNeedsConfirmation(false)
    if (result.errorCode === 'stale_roles') {
      setError('Roles changed since this panel was opened. Close it and reload before saving.')
      return
    }
    if (result.status !== 200) {
      setError('Roles could not be updated. The account or available roles may have changed.')
      return
    }
    const updated = assignments(result.data)
    setOriginal(updated); setSelected(updated)
    setNotice('Roles updated.')
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (!window.confirm(selected.length === 0
      ? 'Removing all roles prevents this account from signing in. Continue?'
      : 'Changing roles signs the affected account out. Continue?')) return
    setBusy(true); setError(''); setNotice('')
    try { await applyRoles() }
    catch { setError('Roles could not be updated. Try again.') }
    finally { setBusy(false) }
  }

  async function confirmAndSave(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError('')
    let verified = false
    try {
      const confirm = confirmationMethod === 'recovery' ? reauthenticateRecovery
        : confirmationMethod === 'password' ? reauthenticatePassword : reauthenticateTotp
      const proof = confirmationMethod === 'webauthn' ? await reauthenticateWebAuthn() : await confirm(confirmationMethod === 'password' ? confirmationCode : confirmationCode.trim())
      if (proof.status !== 200) {
        setError(proof.errorMessage ?? 'Identity confirmation failed. Try again.')
        return
      }
      verified = true
      const authorized = await authorizeGrantChanges()
      if (authorized.status === 403) { onDenied(); return }
      if (authorized.status !== 200) {
        setError('Administrator verification could not be completed. Sign in and try again.')
        return
      }
      await applyRoles()
    } catch (cause) { setError(confirmationMethod === 'webauthn' && !verified ? webAuthnError(cause) : 'The account service is unavailable. Try again.') }
    finally { setConfirmationCode(''); setBusy(false) }
  }

  return (
    <Dialog labelledBy="account-roles-heading" busy={busy} onCancel={onClose}><section aria-labelledby="account-roles-heading">
      <h3 id="account-roles-heading" ref={headingRef} tabIndex={-1}>Roles for {email}</h3>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      {!roles && !error && <p role="status">Loading roles…</p>}
      {roles && !needsConfirmation && <form onSubmit={save}>
        <p>You may be asked to confirm your identity when saving changes.</p>
        <fieldset disabled={busy || needsConfirmation}>
          <legend>Account roles</legend>
          {roles.length === 0 ? <p>No roles are available.</p> : roles.map((role) => (
            <label key={role.id} className="role-choice">
              <input type="checkbox" checked={selected.includes(role.id)} onChange={(event) => setSelected((current) => event.target.checked ? [...current, role.id].sort((a, b) => a - b) : current.filter((id) => id !== role.id))} />
              {role.name}
            </label>
          ))}
        </fieldset>
        <button type="submit" disabled={busy || needsConfirmation || selected.length > 200}>Save roles</button>
        {selected.length > 200 && <p role="alert">At most 200 roles can be assigned to an account.</p>}
      </form>}
      {needsConfirmation && <form onSubmit={confirmAndSave}>
        <h4>Additional verification needed</h4>
        <p>Verify your identity to save these roles. Your changes have not been saved yet.</p>
        <label htmlFor="grant-confirmation-method">Confirmation method</label>
        <select id="grant-confirmation-method" value={confirmationMethod} onChange={(event) => { setConfirmationMethod(event.target.value); setConfirmationCode('') }}>
          <option value="totp">Authenticator code</option>
          <option value="webauthn">Security key or passkey</option>
          <option value="recovery">Recovery code</option>
          <option value="password">Password</option>
        </select>
        {confirmationMethod !== 'webauthn' && <><label htmlFor="grant-confirmation">{confirmationMethod === 'password' ? 'Password' : 'Code'}</label>
        <input autoFocus id="grant-confirmation" type={confirmationMethod === 'password' ? 'password' : 'text'} autoComplete={confirmationMethod === 'password' ? 'current-password' : 'one-time-code'} required value={confirmationCode} onChange={(event) => setConfirmationCode(event.target.value)} /></>}
        <button type="submit" disabled={busy}>Verify and save roles</button>
        <button type="button" disabled={busy} onClick={() => { setNeedsConfirmation(false); setConfirmationCode(''); setError('') }}>Back to editing</button>
        <button type="button" disabled={busy} onClick={onClose}>Cancel</button>
      </form>}
      {!needsConfirmation && <button type="button" disabled={busy} onClick={onClose}>Close</button>}
    </section></Dialog>
  )
}
