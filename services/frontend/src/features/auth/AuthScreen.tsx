import { useEffect, useState, type FormEvent } from 'react'
import {
  completeRecovery,
  completeTotp,
  loadAccountState,
  requestPasswordReset,
  resendVerification,
  resetPassword,
  signIn,
  signOut,
  signUp,
  verifyEmail,
  type AccountState,
} from './api'

type Action = () => Promise<{ status: number; errorMessage?: string }>
type SignedOutMode = 'signin' | 'signup' | 'forgot' | 'reset'

function initialResetKey(): string {
  const params = new URLSearchParams(window.location.search)
  const queryKey = params.get('reset_key')
  if (queryKey) return queryKey
  const match = window.location.pathname.match(/\/account\/password\/reset\/key\/([^/]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

export function AuthScreen() {
  const prefilledKey = initialResetKey()
  const [account, setAccount] = useState<AccountState | null>(null)
  const [mode, setMode] = useState<SignedOutMode>(prefilledKey ? 'reset' : 'signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [code, setCode] = useState('')
  const [resetKey, setResetKey] = useState(prefilledKey)
  const [useRecovery, setUseRecovery] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    loadAccountState().then((state) => {
      if (active) setAccount(state)
    }).catch(() => {
      if (active) setError('The account service is unavailable. Try again.')
    })
    return () => { active = false }
  }, [])

  function switchMode(next: SignedOutMode) {
    setMode(next)
    setPassword('')
    setCode('')
    setError('')
    setNotice('')
  }

  async function submit(
    action: Action,
    failure: string,
    operation: 'login' | 'signup' | 'verify' | 'resend' | 'forgot' | 'reset' | 'challenge' | 'logout',
  ) {
    if (busy) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const response = await action()
      const state = await loadAccountState()
      setAccount(state)
      const pendingStep = (operation === 'login' || operation === 'signup') &&
        response.status === 401 &&
        (state.kind === 'mfa-challenge' || state.kind === 'verify-email')
      const signedOut = operation === 'logout' && state.kind === 'signed-out'
      const resetCompleted = operation === 'reset' && response.status === 401
      if (resetCompleted) {
        setMode('signin')
        setResetKey('')
        setNotice('Your password has been updated. Sign in with your new password.')
        return
      }
      if (response.status >= 400 && !pendingStep && !signedOut) {
        setError(response.errorMessage ?? failure)
        return
      }
      if (operation === 'resend') {
        setNotice('A new verification code has been sent if your session is pending.')
      } else if (operation === 'forgot') {
        setNotice('If an account with a password exists for that email, a reset link has been sent.')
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

  function handleSignUp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(() => signUp(email, password), 'Registration could not be completed.', 'signup')
    setPassword('')
  }

  function handleVerifyEmail(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(() => verifyEmail(code.trim()), 'The verification code could not be confirmed.', 'verify')
    setCode('')
  }

  function handleResend() {
    void submit(resendVerification, 'Please wait before requesting another verification code.', 'resend')
  }

  function handleForgot(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(() => requestPasswordReset(email), 'Password recovery request could not be sent.', 'forgot')
  }

  function handleReset(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(() => resetPassword(resetKey.trim(), password), 'Password reset could not be completed.', 'reset')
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
      {notice && <p role="status">{notice}</p>}
      {!account && !error && <p role="status">Checking your session…</p>}
      {!account && error && <button onClick={() => window.location.reload()}>Retry</button>}

      {account?.kind === 'signed-out' && mode === 'signin' && (
        <>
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
          <div>
            <button type="button" disabled={busy} onClick={() => switchMode('signup')}>
              Create account
            </button>
            <button type="button" disabled={busy} onClick={() => switchMode('forgot')}>
              Reset password
            </button>
          </div>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'signup' && (
        <>
          <form onSubmit={handleSignUp}>
            <h2>Create account</h2>
            <label htmlFor="signup-email">Email</label>
            <input id="signup-email" type="email" autoComplete="email" required
              value={email} onChange={(event) => setEmail(event.target.value)} />
            <label htmlFor="signup-password">Passphrase</label>
            <input id="signup-password" type="password" autoComplete="new-password"
              required value={password}
              onChange={(event) => setPassword(event.target.value)} />
            <button type="submit" disabled={busy}>Create account</button>
          </form>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>
            Back to sign in
          </button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'forgot' && (
        <>
          <form onSubmit={handleForgot}>
            <h2>Reset password</h2>
            <label htmlFor="forgot-email">Email</label>
            <input id="forgot-email" type="email" autoComplete="email" required
              value={email} onChange={(event) => setEmail(event.target.value)} />
            <button type="submit" disabled={busy}>Send reset link</button>
          </form>
          <div>
            <button type="button" disabled={busy} onClick={() => switchMode('reset')}>
              I have a reset key
            </button>
            <button type="button" disabled={busy} onClick={() => switchMode('signin')}>
              Back to sign in
            </button>
          </div>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'reset' && (
        <>
          <form onSubmit={handleReset}>
            <h2>Choose a new password</h2>
            <label htmlFor="reset-key">Reset key</label>
            <input id="reset-key" type="text" required
              value={resetKey} onChange={(event) => setResetKey(event.target.value)} />
            <label htmlFor="reset-password">New passphrase</label>
            <input id="reset-password" type="password" autoComplete="new-password"
              required value={password}
              onChange={(event) => setPassword(event.target.value)} />
            <button type="submit" disabled={busy}>Update password</button>
          </form>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>
            Back to sign in
          </button>
        </>
      )}

      {account?.kind === 'verify-email' && (
        <>
          <h2>Verify your email</h2>
          <p>Check your email for the verification code before signing in.</p>
          <form onSubmit={handleVerifyEmail}>
            <label htmlFor="verify-code">Verification code</label>
            <input id="verify-code" type="text" autoComplete="one-time-code" required
              value={code} onChange={(event) => setCode(event.target.value)} />
            <button type="submit" disabled={busy}>Verify email</button>
          </form>
          <button type="button" disabled={busy} onClick={handleResend}>
            Resend code
          </button>
        </>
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
