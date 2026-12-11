const AUTH_PATH = '/api/auth/'

export type AuthUser = { id: string; email?: string; display?: string }
type AuthFlow = { id: string; is_pending: boolean; types: string[] }

export type AccountState =
  | { kind: 'signed-out' }
  | { kind: 'verify-email' }
  | { kind: 'mfa-challenge'; types: string[] }
  | { kind: 'signed-in'; user: AuthUser }
  | { kind: 'restricted'; user: AuthUser }
  | { kind: 'denied' }

type AuthResponse = {
  status: number
  authenticated: boolean
  user?: AuthUser
  flows: AuthFlow[]
  errorMessage?: string
}

async function readJson(response: Response): Promise<Record<string, unknown>> {
  try {
    const value: unknown = await response.json()
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      return value as Record<string, unknown>
    }
  } catch {
    // Invalid JSON is reported through the common response error below.
  }
  throw new Error('The service returned an unreadable response.')
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {}
}

async function readAuth(response: Response): Promise<AuthResponse> {
  const body = await readJson(response)
  const data = record(body.data)
  const rawUser = record(data.user)
  const rawFlows = Array.isArray(data.flows) ? data.flows : []
  const meta = record(body.meta)
  const flows = rawFlows.map((value): AuthFlow | null => {
    const flow = record(value)
    if (typeof flow.id !== 'string') return null
    return {
      id: flow.id,
      is_pending: flow.is_pending === true,
      types: Array.isArray(flow.types)
        ? flow.types.filter((type): type is string => typeof type === 'string')
        : [],
    }
  }).filter((flow): flow is AuthFlow => flow !== null)
  const errors = Array.isArray(body.errors) ? body.errors : []
  const firstError = errors.map(record).find((item) => typeof item.message === 'string')
  return {
    status: response.status,
    authenticated: meta.is_authenticated === true,
    user: typeof rawUser.id === 'string'
      ? {
          id: rawUser.id,
          ...(typeof rawUser.email === 'string' ? { email: rawUser.email } : {}),
          ...(typeof rawUser.display === 'string' ? { display: rawUser.display } : {}),
        }
      : undefined,
    flows,
    ...(typeof firstError?.message === 'string' ? { errorMessage: firstError.message } : {}),
  }
}

async function csrfToken(): Promise<string> {
  const response = await fetch(`${AUTH_PATH}csrf/`, {
    credentials: 'same-origin',
    cache: 'no-store',
  })
  if (!response.ok) throw new Error('The service is unavailable.')
  const body = await readJson(response)
  if (typeof body.csrfToken !== 'string') {
    throw new Error('The service did not provide a request token.')
  }
  return body.csrfToken
}

async function changeSession(
  path: string,
  method: 'POST' | 'DELETE',
  payload?: Record<string, string>,
): Promise<AuthResponse> {
  const token = await csrfToken()
  const response = await fetch(`${AUTH_PATH}${path}`, {
    method,
    credentials: 'same-origin',
    headers: {
      'X-CSRFToken': token,
      ...(payload ? { 'Content-Type': 'application/json' } : {}),
    },
    body: payload ? JSON.stringify(payload) : undefined,
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return readAuth(response)
}

export async function loadAccountState(): Promise<AccountState> {
  const session = await fetch(`${AUTH_PATH}session/`, {
    credentials: 'same-origin',
    cache: 'no-store',
  })
  if (session.status >= 500) throw new Error('The service is unavailable.')
  const auth = await readAuth(session)
  if (auth.status === 401) {
    const pending = auth.flows.find((flow) => flow.is_pending)
    if (pending?.id === 'mfa_authenticate') {
      return { kind: 'mfa-challenge', types: pending.types }
    }
    if (pending?.id === 'verify_email') return { kind: 'verify-email' }
    return { kind: 'signed-out' }
  }
  if (auth.status !== 200 || !auth.authenticated || !auth.user) {
    return { kind: 'denied' }
  }
  const profile = await fetch(`${AUTH_PATH}profile/`, {
    credentials: 'same-origin',
    cache: 'no-store',
  })
  if (profile.status === 403) {
    const detail = await readJson(profile)
    return detail.error === 'mfa_required'
      ? { kind: 'restricted', user: auth.user }
      : { kind: 'denied' }
  }
  if (profile.status === 401) return { kind: 'signed-out' }
  if (!profile.ok) throw new Error('The account could not be loaded.')
  return { kind: 'signed-in', user: auth.user }
}

export function signIn(email: string, password: string): Promise<AuthResponse> {
  return changeSession('login/', 'POST', { email, password })
}

export function signUp(email: string, password: string): Promise<AuthResponse> {
  return changeSession('signup/', 'POST', { email, password })
}

export function verifyEmail(key: string): Promise<AuthResponse> {
  return changeSession('email/verify/', 'POST', { key })
}

export function resendVerification(): Promise<AuthResponse> {
  return changeSession('email/resend/', 'POST', {})
}

export function requestPasswordReset(email: string): Promise<AuthResponse> {
  return changeSession('password/request/', 'POST', { email })
}

export function resetPassword(key: string, password: string): Promise<AuthResponse> {
  return changeSession('password/reset/', 'POST', { key, password })
}

export function completeTotp(code: string): Promise<AuthResponse> {
  return changeSession('mfa/authenticate/', 'POST', { code })
}

export function completeRecovery(code: string): Promise<AuthResponse> {
  return changeSession('mfa/recovery/authenticate/', 'POST', { code })
}

export function signOut(): Promise<AuthResponse> {
  return changeSession('session/', 'DELETE')
}
