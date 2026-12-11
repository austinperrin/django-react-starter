import { useEffect, useState, type FormEvent } from 'react'
import {
  completeRecovery,
  completeTotp,
  loadAccountState,
  signIn,
  signOut,
  type AccountState,
} from './api'

type Action = () => Promise<{ status: number }>

export function AuthScreen() {
  const [account, setAccount] = useState<AccountState | null>(null)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [useRecovery, setUseRecovery] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    loadAccountState().then((state) => {
      if (active) setAccount(state)
    }).catch(() => {
      if (active) setError('The account service is unavailable. Try again.')
    })
    return () => { active = false }
  }, [])

  async function submit(action: Action, failure: string, operation: 'login' | 'challenge' | 'logout') {
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const response = await action()
      const state = await loadAccountState()
      setAccount(state)
      const pendingStep = operation === 'login' && response.status === 401 && (
        state.kind === 'mfa-challenge' || state.kind === 'verify-email'
      )
      const signedOut = operation === 'logout' && state.kind === 'signed-out'
      if (response.status >= 400 && !pendingStep && !signedOut) {
        setError(failure)
      }
    } catch {
      setError('The account service is unavailable. Try again.')
    } finally {
      setBusy(false)
    }
  }

  function handleSignIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(() => signIn(email, password), 'Sign in could not be completed.', 'login')
    setPassword('')
  }

  function handleChallenge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const action = useRecovery ? completeRecovery : completeTotp
    void submit(() => action(code), 'The code could not be verified.', 'challenge')
    setCode('')
  }

  function handleSignOut() {
    void submit(signOut, 'Sign out could not be completed.', 'logout')
  }

  return (
    <section aria-labelledby="account-heading">
      <h1 id="account-heading">Account</h1>
      {error && <p role="alert">{error}</p>}
      {!account && !error && <p role="status">Checking your session…</p>}
      {!account && error && <button onClick={() => window.location.reload()}>Retry</button>}

      {account?.kind === 'signed-out' && (
        <form onSubmit={handleSignIn}>
          <h2>Sign in</h2>
          <label htmlFor="email">Email</label>
          <input id="email" type="email" autoComplete="username" required
            value={email} onChange={(event) => setEmail(event.target.value)} />
          <label htmlFor="password">Password</label>
          <input id="password" type="password" autoComplete="current-password"
            required value={password}
            onChange={(event) => setPassword(event.target.value)} />
          <button type="submit" disabled={busy}>Sign in</button>
        </form>
      )}

      {account?.kind === 'mfa-challenge' && (
        <>
          <h2>Confirm your sign in</h2>
          {account.types.includes('totp') || useRecovery ? (
            <form onSubmit={handleChallenge}>
              <label htmlFor="code">
                {useRecovery ? 'Recovery code' : 'Authenticator code'}
              </label>
              <input id="code" type="text" autoComplete="one-time-code"
                required value={code}
                onChange={(event) => setCode(event.target.value)} />
              <button type="submit" disabled={busy}>Continue</button>
            </form>
          ) : <p>Another verification method is required for this account.</p>}
          <button type="button" disabled={busy} onClick={() => {
            setUseRecovery(!useRecovery)
            setCode('')
            setError('')
          }}>{useRecovery ? 'Use authenticator code' : 'Use recovery code'}</button>
        </>
      )}

      {account?.kind === 'verify-email' && (
        <p>Check your email for the verification code before signing in.</p>
      )}
      {account?.kind === 'signed-in' && (
        <p>Signed in as {account.user.display ?? account.user.email ?? 'your account'}.</p>
      )}
      {account?.kind === 'restricted' && (
        <p>Your account needs a security method before access is available.</p>
      )}
      {account?.kind === 'denied' && (
        <p>Account access is currently unavailable.</p>
      )}
      {account && account.kind !== 'signed-out' && (
        <button type="button" disabled={busy} onClick={handleSignOut}>Sign out</button>
      )}
    </section>
  )
}
