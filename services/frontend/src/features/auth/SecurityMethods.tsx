import { useEffect, useState } from 'react'
import { getSecurityMethods } from './api'
import { TotpSetup } from './TotpSetup'
import { RemoveTotp } from './RemoveTotp'
import { PasskeySetup } from './PasskeySetup'
import { RemovePasskey } from './RemovePasskey'

type Method = { id: number; type: string; available: boolean; name?: string }
type Props = { onChangeComplete: (action: 'enabled' | 'removed', first?: boolean) => Promise<void> }

export function SecurityMethods({ onChangeComplete }: Props) {
  const [methods, setMethods] = useState<Method[] | null>(null)
  const [setup, setSetup] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [passkeySetup, setPasskeySetup] = useState(false)
  const [passkeyToRemove, setPasskeyToRemove] = useState<Method | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getSecurityMethods().then((result) => {
      if (!active) return
      if (result.status !== 200 || !Array.isArray(result.data.factors)) throw new Error('Methods unavailable')
      const rows: Method[] = result.data.factors.map((value: unknown) => {
        if (!value || typeof value !== 'object') throw new Error('Invalid security method')
        const row = value as Record<string, unknown>
        if (!Number.isSafeInteger(row.id) || typeof row.type !== 'string' || typeof row.available !== 'boolean') throw new Error('Invalid security method')
        return { id: row.id as number, type: row.type, available: row.available, ...(typeof row.name === 'string' && row.name ? { name: row.name } : {}) }
      })
      setMethods(rows)
    }).catch(() => { if (active) setError('Security methods could not be loaded. Sign in again if your session has expired.') })
    return () => { active = false }
  }, [])

  return <section aria-labelledby="security-methods-heading">
    <h3 id="security-methods-heading">Security methods</h3>
    {error && <p role="alert">{error}</p>}
    {!methods && !error && <p role="status">Loading security methods…</p>}
    {methods && (methods.length ? <ul className="security-method-list">{methods.map((method) => (
      <li key={method.id} className="security-method-item">
        <div className="security-method-details">
          <span className="security-method-name">{method.type === 'totp' ? 'Authenticator app' : method.type === 'webauthn' ? method.name || 'Security key or passkey' : 'Security method'}</span>
          {!method.available && <span className="security-method-status">Unavailable</span>}
        </div>
        {method.type === 'totp' && <button type="button" onClick={() => setRemoving(true)}>Remove authenticator</button>}
        {method.type === 'webauthn' && <button type="button" aria-label={`Remove ${method.name || 'security key or passkey'}`} onClick={() => setPasskeyToRemove(method)}>Remove</button>}
      </li>
    ))}</ul> : <>
      <p>No security method is set up. Add one for an additional sign-in check.</p>
    </>)}
    {methods?.some((method) => !method.available) && <p>A security method is unavailable. To replace it, add another method using an available method or an unused recovery code, then remove the unavailable method. Contact an administrator if you cannot confirm your identity.</p>}
    {methods && methods.filter((method) => method.available).length === 1 && <p>A second security method or recovery codes can help you sign in if you lose this method.</p>}
    {methods && !methods.some((method) => method.type === 'totp') && <button type="button" onClick={() => setSetup(true)}>Set up an authenticator</button>}
    {methods && <button type="button" onClick={() => setPasskeySetup(true)}>Add security key or passkey</button>}
    {setup && methods && <TotpSetup hasMethods={methods.length > 0} onCancel={() => setSetup(false)} onComplete={() => onChangeComplete('enabled', methods.length === 0)} />}
    {passkeySetup && methods && <PasskeySetup methods={methods} onCancel={() => setPasskeySetup(false)} onComplete={() => onChangeComplete('enabled', methods.length === 0)} />}
    {removing && <RemoveTotp onCancel={() => setRemoving(false)} onComplete={() => onChangeComplete('removed')} />}
    {passkeyToRemove && <RemovePasskey id={passkeyToRemove.id} name={passkeyToRemove.name || 'Security key or passkey'} onCancel={() => setPasskeyToRemove(null)} onComplete={() => onChangeComplete('removed')} />}
  </section>
}
