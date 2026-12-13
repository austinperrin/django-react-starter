import { useEffect, useState } from 'react'
import { getSecurityMethods } from './api'
import { TotpSetup } from './TotpSetup'
import { RemoveTotp } from './RemoveTotp'

type Method = { id: number; type: string }
type Props = { onChangeComplete: (action: 'enabled' | 'removed') => Promise<void> }

export function SecurityMethods({ onChangeComplete }: Props) {
  const [methods, setMethods] = useState<Method[] | null>(null)
  const [setup, setSetup] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    getSecurityMethods().then((result) => {
      if (!active) return
      if (result.status !== 200 || !Array.isArray(result.data.factors)) throw new Error('Methods unavailable')
      const rows: Method[] = result.data.factors.map((value: unknown) => {
        if (!value || typeof value !== 'object') throw new Error('Invalid security method')
        const row = value as Record<string, unknown>
        if (!Number.isSafeInteger(row.id) || typeof row.type !== 'string') throw new Error('Invalid security method')
        return { id: row.id as number, type: row.type }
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
        <span className="security-method-name">{method.type === 'totp' ? 'Authenticator app' : method.type === 'webauthn' ? 'Security key or passkey' : 'Security method'}</span>
        {method.type === 'totp' && <button type="button" onClick={() => setRemoving(true)}>Remove authenticator</button>}
      </li>
    ))}</ul> : <>
      <p>No security method is set up. You can add an authenticator app for an additional sign-in check.</p>
      <button type="button" onClick={() => setSetup(true)}>Set up an authenticator</button>
    </>)}
    {setup && <TotpSetup onCancel={() => setSetup(false)} onComplete={() => onChangeComplete('enabled')} />}
    {removing && <RemoveTotp onCancel={() => setRemoving(false)} onComplete={() => onChangeComplete('removed')} />}
  </section>
}
