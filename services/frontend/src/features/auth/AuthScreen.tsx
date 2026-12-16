import { SignedInWorkspace } from './SignedInWorkspace'
import { TotpSetup } from './TotpSetup'
import { completeReactivation, requestReactivation } from './api'
import { useEffect, useState, type FormEvent } from 'react'
import {
  completeRecovery,
  completeRegistration,
  completeClaim,
  checkClaim,
  requestClaim,
  completeTotp,
  completeWebAuthn,
  webAuthnError,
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
type SignedOutMode = 'signin' | 'signup' | 'forgot' | 'reset' | 'reactivate' | 'registration-complete' | 'registration-sent' | 'reset-sent' | 'reset-done' | 'registration-done' | 'reactivation-sent' | 'reactivation-done' | 'claim' | 'claim-request' | 'claim-sent'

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
  const [recoveryCodesVisible, setRecoveryCodesVisible] = useState(false)
  const claimMatch = window.location.pathname.match(/^\/account\/claim\/([^/]+)\/?$/)
  const [claimToken] = useState(() => claimMatch ? decodeURIComponent(claimMatch[1]) : '')
  const registrationMatch = window.location.pathname.match(/^\/account\/register\/([^/]+)\/?$/)
  const [registrationToken] = useState(() => registrationMatch ? decodeURIComponent(registrationMatch[1]) : '')
  const reactivationMatch = window.location.pathname.match(/^\/account\/reactivate\/([^/]+)\/?$/)
  const [reactivationToken, setReactivationToken] = useState(() => reactivationMatch ? decodeURIComponent(reactivationMatch[1]) : '')
  const [mode, setMode] = useState<SignedOutMode>(prefilledKey ? 'reset' : claimMatch ? 'claim' : registrationMatch ? 'registration-complete' : reactivationMatch ? 'reactivate' : window.location.pathname.replace(/\/$/, '') === '/account/password/reset' ? 'forgot' : 'signin')
  const [claimStatus, setClaimStatus] = useState<'checking' | 'valid' | 'invalid' | 'unavailable'>('checking')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmation, setConfirmation] = useState('')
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

  useEffect(() => {
    if (!claimToken) return
    let active = true
    checkClaim(claimToken).then((result) => {
      if (active) setClaimStatus(result.status === 200 ? 'valid' : result.status === 400 ? 'invalid' : 'unavailable')
    }).catch(() => { if (active) setClaimStatus('unavailable') })
    return () => { active = false }
  }, [claimToken])

  function switchMode(next: SignedOutMode) {
    setMode(next)
    setPassword('')
    setConfirmation('')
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
      if (signedOut) setMode('signin')
      const resetCompleted = operation === 'reset' && response.status === 401
      if (resetCompleted) {
        setMode('reset-done')
        setResetKey('')
        window.history.replaceState(null, '', '/')
        return
      }
      if (response.status >= 400 && !pendingStep && !signedOut) {
        setError(response.errorMessage ?? failure)
        return
      }
      if (operation === 'resend') {
        setNotice('A new verification code has been sent if your session is pending.')
      } else if (operation === 'forgot') {
        setMode('reset-sent')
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

  async function handleSignUp(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await signUp(email)
      if (result.status >= 400) setError(result.errorMessage ?? 'Registration request could not be completed.')
      else setMode('registration-sent')
    } catch { setError('The account service is unavailable. Try again.') }
    finally { setBusy(false) }
  }

  async function handleRegistrationComplete(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (password !== confirmation) {
      setError('The passwords do not match. Please try again.')
      setConfirmation('')
      return
    }
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await completeRegistration(registrationToken, password)
      if (result.status >= 400) setError(result.errorMessage ?? 'The link is invalid or expired, or the account could not be created.')
      else {
        window.history.replaceState(null, '', '/')
        setMode('registration-done')
      }
    } catch { setError('The account service is unavailable. Try again.') }
    finally { setPassword(''); setConfirmation(''); setBusy(false) }
  }

  async function handleClaim(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    if (mode === 'claim' && password !== confirmation) {
      setError('The passwords do not match. Please try again.')
      setConfirmation('')
      return
    }
    setBusy(true); setError(''); setNotice('')
    try {
      const result = mode === 'claim' ? await completeClaim(claimToken, password) : await requestClaim(email)
      if (result.status >= 400) setError(result.errorMessage ?? 'The link may be invalid or expired. Request a new link below.')
      else if (mode === 'claim') {
        window.history.replaceState(null, '', '/')
        setMode('registration-done')
      } else setMode('claim-sent')
    } catch { setError('The account service is unavailable. Try again.') }
    finally { setPassword(''); setConfirmation(''); setBusy(false) }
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
    if (password !== confirmation) {
      setError('The passwords do not match. Please try again.')
      setConfirmation('')
      return
    }
    void submit(() => resetPassword(resetKey.trim(), password), 'Password reset could not be completed.', 'reset')
    setPassword('')
    setConfirmation('')
  }

  function handleChallenge(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const action = useRecovery ? completeRecovery : completeTotp
    void submit(() => action(code), 'The code could not be verified.', 'challenge')
    setCode('')
  }

  async function handleWebAuthn() {
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      const response = await completeWebAuthn()
      setAccount(await loadAccountState())
      if (response.status >= 400) setError(response.errorMessage ?? 'Your security key could not be verified.')
    } catch (cause) {
      setError(webAuthnError(cause))
    } finally { setBusy(false) }
  }

  async function handleReactivation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy) return
    setBusy(true); setError(''); setNotice('')
    try {
      const result = reactivationToken ? await completeReactivation(reactivationToken) : await requestReactivation(email)
      if (result.status >= 400) setError(result.errorMessage ?? 'The request could not be completed. The link may be invalid or expired.')
      else if (reactivationToken) {
        setReactivationToken(''); window.history.replaceState(null, '', '/'); setMode('reactivation-done')
      } else setMode('reactivation-sent')
    } catch { setError('The account service is unavailable. Try again.') }
    finally { setBusy(false) }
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
            <input autoFocus id="email" type="email" autoComplete="username" required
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
            <button type="button" disabled={busy} onClick={() => switchMode('reactivate')}>Reactivate account</button>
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
            <input autoFocus id="signup-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
            <button type="submit" disabled={busy}>Continue with setup</button>
          </form>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'registration-sent' && (
        <>
          <h2>Check your email</h2>
          <p>If this address can be used, we will send instructions to continue. Follow the instructions in the email to finish account setup or recover an existing account.</p>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'registration-complete' && (
        <form onSubmit={handleRegistrationComplete}>
          <h2>Finish account setup</h2>
          <p>Choose a password to confirm this registration.</p>
          <label htmlFor="signup-password">Password</label>
          <input autoFocus id="signup-password" type="password" autoComplete="new-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
          <label htmlFor="signup-confirmation">Confirm password</label>
          <input id="signup-confirmation" type="password" autoComplete="new-password" required value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
          <button type="submit" disabled={busy}>Complete account setup</button>
        </form>
      )}

      {account?.kind === 'signed-out' && mode === 'claim' && (
        <>
          {claimStatus === 'checking' && <p role="status">Checking your setup link…</p>}
          {claimStatus === 'invalid' && <p>This setup link is invalid or expired. Request a new link to continue.</p>}
          {claimStatus === 'unavailable' && <p role="alert">The setup link could not be checked. Please try again later.</p>}
          {claimStatus === 'valid' && <form onSubmit={handleClaim}>
            <h2>Complete account setup</h2>
            <p>Choose a new password to verify your email and complete setup.</p>
            <label htmlFor="claim-password">Password</label>
            <input autoFocus id="claim-password" type="password" autoComplete="new-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
            <label htmlFor="claim-confirmation">Confirm password</label>
            <input id="claim-confirmation" type="password" autoComplete="new-password" required value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
            <button disabled={busy}>Complete account setup</button>
          </form>}
          <button type="button" disabled={busy} onClick={() => switchMode('claim-request')}>Request a new setup link</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'claim-request' && (
        <form onSubmit={handleClaim}>
          <h2>Request a new setup link</h2>
          <label htmlFor="claim-email">Email</label>
          <input autoFocus id="claim-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
          <button disabled={busy}>Send setup link</button>
        </form>
      )}

      {account?.kind === 'signed-out' && mode === 'claim-sent' && (
        <>
          <h2>Check your email</h2>
          <p>If your account is eligible, a new setup link has been sent.</p>
          <button type="button" onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'reset-sent' && (
        <>
          <h2>Check your email</h2>
          <p>If the account is eligible, a password reset link has been sent. Follow the instructions in the email to continue.</p>
          <button type="button" onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'reactivation-sent' && (
        <>
          <h2>Check your email</h2>
          <p>If the account is eligible, a reactivation link has been sent. Suspended accounts require administrator assistance.</p>
          <button type="button" onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && (mode === 'reset-done' || mode === 'registration-done' || mode === 'reactivation-done') && (
        <>
          <h2>{mode === 'reset-done' ? 'Password updated' : mode === 'registration-done' ? 'Account setup complete' : 'Account reactivated'}</h2>
          <p>You can now sign in.</p>
          <button type="button" onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'forgot' && (
        <>
          <form onSubmit={handleForgot}>
            <h2>Reset password</h2>
            <label htmlFor="forgot-email">Email</label>
            <input autoFocus id="forgot-email" type="email" autoComplete="email" required
              value={email} onChange={(event) => setEmail(event.target.value)} />
            <button type="submit" disabled={busy}>Send reset link</button>
          </form>
          <div>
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
            <label htmlFor="reset-password">New password</label>
            <input autoFocus id="reset-password" type="password" autoComplete="new-password"
              required value={password}
              onChange={(event) => setPassword(event.target.value)} />
            <label htmlFor="reset-confirmation">Confirm new password</label>
            <input id="reset-confirmation" type="password" autoComplete="new-password" required
              value={confirmation} onChange={(event) => setConfirmation(event.target.value)} />
            <button type="submit" disabled={busy}>Update password</button>
          </form>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>
            Back to sign in
          </button>
        </>
      )}

      {account?.kind === 'signed-out' && mode === 'reactivate' && (
        <>
          <form onSubmit={handleReactivation}>
            <h2>Reactivate account</h2>
            {reactivationToken ? <p>Confirm your account reactivation.</p> : <>
              <label htmlFor="reactivate-email">Email</label>
              <input autoFocus id="reactivate-email" type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} />
              <p>Suspended accounts require administrator assistance.</p>
            </>}
            <button disabled={busy}>{reactivationToken ? 'Reactivate account' : 'Send reactivation link'}</button>
          </form>
          <button type="button" disabled={busy} onClick={() => switchMode('signin')}>Back to sign in</button>
        </>
      )}

      {account?.kind === 'verify-email' && (
        <>
          <h2>Verify your email</h2>
          <p>Check your email for a message about this request. If it contains a verification code, enter it below. If you already have an account, use the sign-in or password reset option instead.</p>
          <p>You are not signed in while verification is pending.</p>
          <form onSubmit={handleVerifyEmail}>
            <label htmlFor="verify-code">Verification code</label>
            <input autoFocus id="verify-code" type="text" autoComplete="one-time-code" required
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
              <input autoFocus key={useRecovery ? 'recovery' : 'totp'} id="code" type="text" autoComplete="one-time-code"
                required value={code}
                onChange={(event) => setCode(event.target.value)} />
              <button type="submit" disabled={busy}>Continue</button>
            </form>
          ) : !account.types.includes('webauthn') && <p>Another verification method is required for this account.</p>}
          {account.types.includes('webauthn') && !useRecovery && (
            <button type="button" disabled={busy} onClick={() => void handleWebAuthn()}>Use security key or passkey</button>
          )}
          <button type="button" disabled={busy} onClick={() => {
            setUseRecovery(!useRecovery)
            setCode('')
            setError('')
          }}>{useRecovery ? 'Back to verification methods' : 'Use recovery code'}</button>
          <p>If you cannot use a security method or recovery code, contact an administrator for help.</p>
        </>
      )}

      {account?.kind === 'signed-in' && (
        <SignedInWorkspace account={account} refresh={async () => setAccount(await loadAccountState())} refreshAfterGrant={async () => {
          const state = await loadAccountState()
          setAccount(state)
          if (state.kind === 'signed-out') {
            setMode('signin')
            setNotice('Your session ended because your access changed. Sign in again to continue.')
          }
        }} onSecurityChangeComplete={async (action, first) => {
          setAccount(await loadAccountState())
          setMode('signin')
          setNotice(first
            ? 'Security method enabled. Sign in again, then visit Security to save recovery codes or add a backup method.'
            : `Security method ${action}. Sign in again to continue.`)
        }} recoveryCodesVisible={recoveryCodesVisible} onRecoveryCodesVisibilityChange={setRecoveryCodesVisible} />
      )}
      {account?.kind === 'restricted' && (
        <>
          <p>Your account needs a security method before access is available.</p>
          <TotpSetup onComplete={async () => {
            setAccount(await loadAccountState())
            setMode('signin')
            setNotice('Authenticator enabled. Sign in again, then visit Security to save recovery codes or add a backup method.')
          }} />
        </>
      )}
      {account?.kind === 'denied' && (
        <p>Account access is currently unavailable.</p>
      )}
      {account && account.kind !== 'signed-out' && (
        <button type="button" disabled={busy || recoveryCodesVisible} onClick={handleSignOut}>
          {account.kind === 'verify-email' ? 'Cancel verification' : account.kind === 'mfa-challenge' ? 'Cancel sign in' : 'Sign out'}
        </button>
      )}
    </section>
  )
}
