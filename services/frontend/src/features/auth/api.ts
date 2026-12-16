const AUTH_PATH = '/api/auth/'

export type AuthUser = { id: string; email?: string; display?: string }
export type UserProfile = {
  id: string
  email: string | null
  username: string | null
  state: string
}
type AuthFlow = { id: string; is_pending: boolean; types: string[] }

export type AccountState =
  | { kind: 'signed-out' }
  | { kind: 'verify-email' }
  | { kind: 'mfa-challenge'; types: string[] }
  | { kind: 'signed-in'; user: AuthUser; profile: UserProfile }
  | { kind: 'restricted'; user: AuthUser }
  | { kind: 'denied' }

export type ApiResult = {
  status: number
  data: Record<string, unknown>
  errorCode?: string
  errorMessage?: string
}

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

async function requestWithCsrf(
  path: string,
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  payload?: Record<string, unknown>,
): Promise<Response> {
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
  return response
}

async function changeSession(
  path: string,
  method: 'POST' | 'DELETE',
  payload?: Record<string, unknown>,
): Promise<AuthResponse> {
  return readAuth(await requestWithCsrf(path, method, payload))
}

async function callAccountApi(
  path: string,
  method: 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  payload?: Record<string, unknown>,
): Promise<ApiResult> {
  const response = await requestWithCsrf(path, method, payload)
  const body = await readJson(response)
  const errors = Array.isArray(body.errors) ? body.errors : []
  const firstError = errors.map(record).find((item) => typeof item.message === 'string')
  return {
    status: response.status,
    data: body,
    ...(typeof body.error === 'string' ? { errorCode: body.error } : {}),
    ...(typeof firstError?.message === 'string' ? { errorMessage: firstError.message } : {}),
  }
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
  const profileBody = await readJson(profile)
  return {
    kind: 'signed-in',
    user: auth.user,
    profile: {
      id: typeof profileBody.id === 'string' ? profileBody.id : auth.user.id,
      email: typeof profileBody.email === 'string' ? profileBody.email : null,
      username: typeof profileBody.username === 'string' ? profileBody.username : null,
      state: typeof profileBody.state === 'string' ? profileBody.state : 'active',
    },
  }
}

export function signIn(email: string, password: string): Promise<AuthResponse> {
  return changeSession('login/', 'POST', { email, password })
}

export function signUp(email: string): Promise<AuthResponse> {
  return changeSession('signup/', 'POST', { email })
}

export function completeRegistration(token: string, password: string): Promise<ApiResult> {
  return callAccountApi('signup/complete/', 'POST', { token, password })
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

export function ensureWebAuthnAvailable(ceremony: 'create' | 'get'): void {
  if (typeof window !== 'undefined' && window.location.protocol === 'http:' && window.location.hostname === '127.0.0.1') {
    const port = window.location.port ? `:${window.location.port}` : ''
    throw new Error(`Security keys and passkeys need localhost for local development. Open http://localhost${port}, sign in again, and try again.`)
  }
  if (typeof PublicKeyCredential === 'undefined' || typeof navigator === 'undefined' ||
      (ceremony === 'create' && (typeof PublicKeyCredential.parseCreationOptionsFromJSON !== 'function' || !navigator.credentials?.create)) ||
      (ceremony === 'get' && (typeof PublicKeyCredential.parseRequestOptionsFromJSON !== 'function' || !navigator.credentials?.get))) {
    throw new Error('This browser cannot use a security key or passkey. Try another verification method or browser.')
  }
}

async function webAuthnChallenge(path: 'webauthn/authenticate/' | 'webauthn/reauthenticate/'): Promise<AuthResponse> {
  ensureWebAuthnAvailable('get')
  const response = await fetch(`${AUTH_PATH}${path}`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (!response.ok) throw new Error('The security key request could not be started. Try again.')
  const body = await readJson(response)
  const options = record(record(record(body.data).request_options).publicKey)
  if (typeof options.challenge !== 'string') {
    throw new Error('The security key request could not be started. Try again.')
  }
  const publicKey = PublicKeyCredential.parseRequestOptionsFromJSON(
    options as unknown as PublicKeyCredentialRequestOptionsJSON,
  )
  const credential = await navigator.credentials.get({ publicKey })
  if (!(credential instanceof PublicKeyCredential) || typeof credential.toJSON !== 'function') {
    throw new Error('The security key could not be used. Try again or choose another method.')
  }
  return changeSession(path, 'POST', { credential: credential.toJSON() })
}

export function completeWebAuthn(): Promise<AuthResponse> {
  return webAuthnChallenge('webauthn/authenticate/')
}

export function reauthenticateWebAuthn(): Promise<AuthResponse> {
  return webAuthnChallenge('webauthn/reauthenticate/')
}

export async function enrollWebAuthn(name: string): Promise<AuthResponse> {
  ensureWebAuthnAvailable('create')
  const response = await fetch(`${AUTH_PATH}webauthn/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (!response.ok) throw new Error('Setup could not be started. Confirm your identity and try again.')
  const body = await readJson(response)
  const options = record(record(record(body.data).creation_options).publicKey)
  if (typeof options.challenge !== 'string') throw new Error('Setup could not be started. Try again.')
  const publicKey = PublicKeyCredential.parseCreationOptionsFromJSON(
    options as unknown as PublicKeyCredentialCreationOptionsJSON,
  )
  const credential = await navigator.credentials.create({ publicKey })
  if (!(credential instanceof PublicKeyCredential) || typeof credential.toJSON !== 'function') {
    throw new Error('The security key could not be created. Try again.')
  }
  return changeSession('webauthn/', 'POST', { name, credential: credential.toJSON() })
}

export function webAuthnError(cause: unknown): string {
  if (cause instanceof DOMException && cause.name === 'NotAllowedError') {
    return 'Security key verification was cancelled or timed out. You can try again.'
  }
  return cause instanceof Error ? cause.message : 'Your security key could not be verified. Try again.'
}

export function signOut(): Promise<AuthResponse> {
  return changeSession('session/', 'DELETE')
}

export function updateProfile(username: string): Promise<ApiResult> {
  return callAccountApi('profile/', 'PUT', { username })
}

export function changePassword(currentPassword: string, newPassword: string): Promise<ApiResult> {
  return callAccountApi('password/change/', 'POST', {
    current_password: currentPassword,
    new_password: newPassword,
  })
}

export function requestEmailChange(email: string): Promise<ApiResult> {
  return callAccountApi('email/change/request/', 'POST', { email })
}

export function completeEmailChange(token: string): Promise<ApiResult> {
  return callAccountApi('email/change/complete/', 'POST', { token })
}

export function deactivateAccount(): Promise<ApiResult> {
  return callAccountApi('deactivate/', 'POST')
}

export function requestReactivation(email: string): Promise<ApiResult> {
  return callAccountApi('reactivate/request/', 'POST', { email })
}

export function completeReactivation(token: string): Promise<ApiResult> {
  return callAccountApi('reactivate/complete/', 'POST', { token })
}

export function reauthenticatePassword(password: string): Promise<AuthResponse> {
  return changeSession('reauthenticate/', 'POST', { password })
}

export function reauthenticateTotp(code: string): Promise<AuthResponse> {
  return changeSession('mfa/reauthenticate/', 'POST', { code })
}

export function reauthenticateRecovery(code: string): Promise<AuthResponse> {
  return changeSession('mfa/recovery/reauthenticate/', 'POST', { code })
}

export function requestClaim(email: string): Promise<ApiResult> {
  return callAccountApi('claim/request/', 'POST', { email })
}

export function checkClaim(token: string): Promise<ApiResult> {
  return callAccountApi('claim/check/', 'POST', { token })
}

export function completeClaim(token: string, password: string): Promise<ApiResult> {
  return callAccountApi('claim/complete/', 'POST', { token, password })
}

export async function getSecurityMethods(): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}factors/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export async function getTotpSetup(): Promise<{ status: number; secret?: string; totpUrl?: string }> {
  const response = await fetch(`${AUTH_PATH}totp/`, { credentials: 'same-origin', cache: 'no-store' })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  const body = await readJson(response)
  const meta = record(body.meta)
  return {
    status: response.status,
    ...(typeof meta.secret === 'string' ? { secret: meta.secret } : {}),
    ...(typeof meta.totp_url === 'string' && meta.totp_url.startsWith('otpauth://totp/')
      ? { totpUrl: meta.totp_url } : {}),
  }
}

export function removeTotp(): Promise<ApiResult> {
  return callAccountApi('totp/', 'DELETE')
}

export function removeWebAuthn(id: number): Promise<ApiResult> {
  return callAccountApi('webauthn/', 'DELETE', { authenticators: [id] })
}

export function activateTotp(code: string): Promise<AuthResponse> {
  return changeSession('totp/', 'POST', { code })
}

export async function getRecoveryCodes(): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}recovery-codes/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  const body = await readJson(response)
  return {
    status: response.status,
    data: body,
    ...(typeof body.error === 'string' ? { errorCode: body.error } : {}),
  }
}

export function generateRecoveryCodes(): Promise<ApiResult> {
  return callAccountApi('recovery-codes/', 'POST')
}

export async function getManagedAccounts(offset = 0): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}accounts/?offset=${offset}`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  const body = await readJson(response)
  return {
    status: response.status,
    data: body,
    ...(typeof body.error === 'string' ? { errorCode: body.error } : {}),
  }
}

export async function getManagedAccount(id: string): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}accounts/${encodeURIComponent(id)}/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export function setSuperuserAccess(id: string, enabled: boolean, expected: boolean): Promise<ApiResult> {
  return callAccountApi(`accounts/${encodeURIComponent(id)}/superuser/`, 'PUT', {
    is_superuser: enabled, expected_is_superuser: expected,
  })
}

export function createManagedAccount(email: string, username: string): Promise<ApiResult> {
  return callAccountApi('accounts/', 'POST', { email, username })
}

export function updateManagedAccount(id: string, payload: { username: string } | { state: string }): Promise<ApiResult> {
  return callAccountApi(`accounts/${encodeURIComponent(id)}/`, 'PATCH', payload)
}

export async function getRolePage(afterId = 0): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}roles/?after_id=${afterId}`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export async function getRole(id: number): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}roles/${id}/`, { credentials: 'same-origin', cache: 'no-store' })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export function updateRole(id: number, name: string, requiresMfa: boolean, expected: { name: string; requires_mfa: boolean }): Promise<ApiResult> {
  return callAccountApi(`roles/${id}/`, 'PATCH', { name, requires_mfa: requiresMfa, expected })
}

export function updateRolePermissions(id: number, permissionIds: number[], expected: { name: string; requires_mfa: boolean; permission_ids: number[] }): Promise<ApiResult> {
  return callAccountApi(`roles/${id}/`, 'PATCH', { permission_ids: permissionIds, expected })
}

export function deleteRole(id: number, expected: { name: string; requires_mfa: boolean; permission_ids: number[] }): Promise<ApiResult> {
  return callAccountApi(`roles/${id}/`, 'DELETE', { expected })
}

export async function getPermissions(offset = 0): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}permissions/?offset=${offset}`, { credentials: 'same-origin', cache: 'no-store' })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export function createRole(name: string, requiresMfa: boolean): Promise<ApiResult> {
  return callAccountApi('roles/', 'POST', { name, requires_mfa: requiresMfa })
}

export async function getAccountPermissions(accountId: string): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}accounts/${encodeURIComponent(accountId)}/permissions/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export function setAccountPermissions(accountId: string, permissionIds: number[], expectedPermissionIds: number[]): Promise<ApiResult> {
  return callAccountApi(`accounts/${encodeURIComponent(accountId)}/permissions/`, 'PUT', { permission_ids: permissionIds, expected_permission_ids: expectedPermissionIds })
}

export async function getAccountRoles(accountId: string): Promise<ApiResult> {
  const response = await fetch(`${AUTH_PATH}accounts/${encodeURIComponent(accountId)}/roles/`, {
    credentials: 'same-origin', cache: 'no-store',
  })
  if (response.status >= 500) throw new Error('The service is unavailable.')
  return { status: response.status, data: await readJson(response) }
}

export function setAccountRoles(accountId: string, roleIds: number[], expectedRoleIds: number[]): Promise<ApiResult> {
  return callAccountApi(`accounts/${encodeURIComponent(accountId)}/roles/`, 'PUT', { role_ids: roleIds, expected_role_ids: expectedRoleIds })
}

export function authorizeGrantChanges(): Promise<ApiResult> {
  return callAccountApi('grant-authorization/', 'POST')
}
