import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import {
  completeRegistration,
  loadAccountState,
  requestPasswordReset,
  resendVerification,
  resetPassword,
  signIn,
  signOut,
  signUp,
  verifyEmail,
} from '../src/features/auth/api.ts'

const originalFetch = globalThis.fetch
const originalCredential = Object.getOwnPropertyDescriptor(globalThis, 'PublicKeyCredential')
const originalNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator')
const originalWindow = Object.getOwnPropertyDescriptor(globalThis, 'window')

afterEach(() => {
  globalThis.fetch = originalFetch
  if (originalCredential) Object.defineProperty(globalThis, 'PublicKeyCredential', originalCredential)
  else Reflect.deleteProperty(globalThis, 'PublicKeyCredential')
  if (originalNavigator) Object.defineProperty(globalThis, 'navigator', originalNavigator)
  else Reflect.deleteProperty(globalThis, 'navigator')
  if (originalWindow) Object.defineProperty(globalThis, 'window', originalWindow)
  else Reflect.deleteProperty(globalThis, 'window')
})

function json(status: number, body: object): Response {
  return Response.json(body, { status })
}

test('rejects numeric loopback passkey ceremonies before contacting the service', async () => {
  const { completeWebAuthn, enrollWebAuthn } = await import('../src/features/auth/api.ts')
  Object.defineProperty(globalThis, 'window', { configurable: true, value: {
    location: { protocol: 'http:', hostname: '127.0.0.1', port: '5173' },
  } })
  globalThis.fetch = async () => { throw new Error('No request should be sent') }
  await assert.rejects(completeWebAuthn(), /Open http:\/\/localhost:5173/)
  await assert.rejects(enrollWebAuthn('Test key'), /Open http:\/\/localhost:5173/)
})

test('signs in with the server challenge and a browser credential', async () => {
  const { completeWebAuthn } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  const publicKey = { challenge: 'server-challenge', rpId: 'localhost' }
  const assertion = { id: 'credential-id', type: 'public-key', response: { signature: 'signed-value' } }
  class TestCredential {
    static parseRequestOptionsFromJSON(options: unknown) {
      assert.deepEqual(options, publicKey)
      return { challenge: new Uint8Array([1, 2]) }
    }
    toJSON() { return assertion }
  }
  Object.defineProperty(globalThis, 'PublicKeyCredential', { configurable: true, value: TestCredential })
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { credentials: {
    get: async (options: unknown) => {
      assert.deepEqual(options, { publicKey: { challenge: new Uint8Array([1, 2]) } })
      return new TestCredential()
    },
  } } })
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (!init?.method) return json(200, { data: { request_options: { publicKey } } })
    return json(200, { meta: { is_authenticated: true } })
  }
  assert.equal((await completeWebAuthn()).status, 200)
  assert.deepEqual(requests.map((request) => request.path), [
    '/api/auth/webauthn/authenticate/', '/api/auth/csrf/', '/api/auth/webauthn/authenticate/',
  ])
  assert.equal(requests[2].init?.body, JSON.stringify({ credential: assertion }))
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('does not submit an assertion if the browser cancels the challenge', async () => {
  const { completeWebAuthn } = await import('../src/features/auth/api.ts')
  class TestCredential { static parseRequestOptionsFromJSON() { return {} } }
  Object.defineProperty(globalThis, 'PublicKeyCredential', { configurable: true, value: TestCredential })
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { credentials: {
    get: async () => { throw new DOMException('Cancelled', 'NotAllowedError') },
  } } })
  let requests = 0
  globalThis.fetch = async () => {
    requests += 1
    return json(200, { data: { request_options: { publicKey: { challenge: 'challenge' } } } })
  }
  await assert.rejects(completeWebAuthn(), { name: 'NotAllowedError' })
  assert.equal(requests, 1)
})

test('uses the reauthentication endpoint for a fresh passkey confirmation', async () => {
  const { reauthenticateWebAuthn } = await import('../src/features/auth/api.ts')
  const paths: string[] = []
  class TestCredential {
    static parseRequestOptionsFromJSON() { return {} }
    toJSON() { return { id: 'key', type: 'public-key', response: {} } }
  }
  Object.defineProperty(globalThis, 'PublicKeyCredential', { configurable: true, value: TestCredential })
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { credentials: {
    get: async () => new TestCredential(),
  } } })
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    paths.push(path)
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (!init?.method) return json(200, { data: { request_options: { publicKey: { challenge: 'challenge' } } } })
    assert.equal((init.headers as Record<string, string>)['X-CSRFToken'], 'token')
    return json(200, { meta: { is_authenticated: true } })
  }
  assert.equal((await reauthenticateWebAuthn()).status, 200)
  assert.deepEqual(paths, ['/api/auth/webauthn/reauthenticate/', '/api/auth/csrf/', '/api/auth/webauthn/reauthenticate/'])
})

test('enrolls a browser credential with the server creation options and CSRF', async () => {
  const { enrollWebAuthn } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  const publicKey = { challenge: 'creation-challenge', user: { id: 'user-id' } }
  const credential = { id: 'new-key', type: 'public-key', response: { attestationObject: 'attestation' } }
  class TestCredential {
    static parseCreationOptionsFromJSON(options: unknown) { assert.deepEqual(options, publicKey); return { challenge: new Uint8Array([5]) } }
    toJSON() { return credential }
  }
  Object.defineProperty(globalThis, 'PublicKeyCredential', { configurable: true, value: TestCredential })
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { credentials: {
    create: async (options: unknown) => { assert.deepEqual(options, { publicKey: { challenge: new Uint8Array([5]) } }); return new TestCredential() },
  } } })
  globalThis.fetch = async (input, init) => {
    const path = String(input); requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (!init?.method) return json(200, { data: { creation_options: { publicKey } } })
    return json(200, { data: {} })
  }
  assert.equal((await enrollWebAuthn('My key')).status, 200)
  assert.deepEqual(requests.map((request) => request.path), ['/api/auth/webauthn/', '/api/auth/csrf/', '/api/auth/webauthn/'])
  assert.equal(requests[2].init?.body, JSON.stringify({ name: 'My key', credential }))
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('does not submit an enrollment when the browser prompt is cancelled', async () => {
  const { enrollWebAuthn } = await import('../src/features/auth/api.ts')
  class TestCredential { static parseCreationOptionsFromJSON() { return {} } }
  Object.defineProperty(globalThis, 'PublicKeyCredential', { configurable: true, value: TestCredential })
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { credentials: {
    create: async () => { throw new DOMException('Cancelled', 'NotAllowedError') },
  } } })
  let requests = 0
  globalThis.fetch = async () => {
    requests += 1
    return json(200, { data: { creation_options: { publicKey: { challenge: 'challenge' } } } })
  }
  await assert.rejects(enrollWebAuthn(''), { name: 'NotAllowedError' })
  assert.equal(requests, 1)
})

test('keeps a pending MFA login separate from a signed-out session', async () => {
  globalThis.fetch = async (input) => {
    assert.equal(input, '/api/auth/session/')
    return json(401, {
      data: { flows: [{ id: 'mfa_authenticate', is_pending: true, types: ['totp'] }] },
      meta: { is_authenticated: false },
    })
  }
  assert.deepEqual(await loadAccountState(), {
    kind: 'mfa-challenge', types: ['totp'],
  })
})

test('does not treat an authenticated but MFA-restricted account as ready', async () => {
  const requests: string[] = []
  globalThis.fetch = async (input) => {
    requests.push(String(input))
    return requests.length === 1
      ? json(200, {
          data: { user: { id: 'user-id', email: 'user@example.test' } },
          meta: { is_authenticated: true },
        })
      : json(403, { error: 'mfa_required' })
  }
  assert.deepEqual(await loadAccountState(), {
    kind: 'restricted', user: { id: 'user-id', email: 'user@example.test' },
  })
  assert.deepEqual(requests, ['/api/auth/session/', '/api/auth/profile/'])
})

test('fetches a fresh CSRF token before password sign-in', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    return requests.length === 1
      ? json(200, { csrfToken: 'fresh-token' })
      : json(401, { data: { flows: [] }, meta: { is_authenticated: false } })
  }
  await signIn('user@example.test', 'example-password')
  assert.equal(requests[0].path, '/api/auth/csrf/')
  assert.equal(requests[1].path, '/api/auth/login/')
  assert.equal(requests[1].init?.method, 'POST')
  assert.equal(requests[1].init?.credentials, 'same-origin')
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'fresh-token')
})

test('uses CSRF and DELETE for sign-out', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    return requests.length === 1
      ? json(200, { csrfToken: 'signout-token' })
      : json(401, { data: { flows: [] }, meta: { is_authenticated: false } })
  }
  await signOut()
  assert.equal(requests[1].path, '/api/auth/session/')
  assert.equal(requests[1].init?.method, 'DELETE')
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'signout-token')
})

test('submits registration requests and legacy verification with CSRF', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    const path = String(input)
    if (path === '/api/auth/csrf/') return json(200, { csrfToken: 'csrf-tok' })
    if (path === '/api/auth/signup/') {
      return json(200, { status: 200 })
    }
    return json(200, { data: { flows: [] }, meta: { is_authenticated: true } })
  }

  const signup = await signUp('new@example.test')
  assert.equal(signup.status, 200)
  assert.equal(requests[1].path, '/api/auth/signup/')
  assert.equal(requests[1].init?.body, JSON.stringify({
    email: 'new@example.test',
  }))

  await verifyEmail('ABCD-EFGH')
  assert.equal(requests[3].path, '/api/auth/email/verify/')
  assert.equal(requests[3].init?.body, JSON.stringify({ key: 'ABCD-EFGH' }))

  await resendVerification()
  assert.equal(requests[5].path, '/api/auth/email/resend/')
  assert.equal(requests[5].init?.body, JSON.stringify({}))
})

test('submits password recovery request and reset with CSRF and surfaces validation message', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    const path = String(input)
    if (path === '/api/auth/csrf/') return json(200, { csrfToken: 'reset-tok' })
    if (path === '/api/auth/password/request/') return json(200, { data: {} })
    return json(400, { errors: [{ message: 'Invalid reset key.' }] })
  }

  const reqRes = await requestPasswordReset('user@example.test')
  assert.equal(reqRes.status, 200)
  assert.equal(requests[1].path, '/api/auth/password/request/')

  const resetRes = await resetPassword('bad-key', 'new-passphrase-value')
  assert.equal(resetRes.status, 400)
  assert.equal(resetRes.errorMessage, 'Invalid reset key.')
  assert.equal(requests[3].path, '/api/auth/password/reset/')
})

test('loads a signed-in profile and submits only the editable username with CSRF', async () => {
  const { updateProfile } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('session/')) return json(200, {
      data: { user: { id: 'user-id', email: 'user@example.test' } },
      meta: { is_authenticated: true },
    })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'profile-token' })
    return json(200, { id: 'user-id', email: 'user@example.test', username: 'old', state: 'active' })
  }
  const state = await loadAccountState()
  assert.equal(state.kind, 'signed-in')
  if (state.kind === 'signed-in') assert.equal(state.profile.username, 'old')
  await updateProfile('new')
  assert.equal(requests[3].init?.method, 'PUT')
  assert.equal(requests[3].init?.body, JSON.stringify({ username: 'new' }))
  assert.equal((requests[3].init?.headers as Record<string, string>)['X-CSRFToken'], 'profile-token')
})

test('surfaces account API errors and sends reactivation tokens', async () => {
  const { completeReactivation, requestEmailChange } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (path.endsWith('email/change/request/')) return json(409, { error: 'address_unavailable' })
    return json(200, { status: 'reactivated' })
  }
  assert.equal((await requestEmailChange('used@example.test')).errorCode, 'address_unavailable')
  assert.equal((await completeReactivation('verification-token')).status, 200)
  assert.equal(requests[3].path, '/api/auth/reactivate/complete/')
  assert.equal(requests[3].init?.body, JSON.stringify({ token: 'verification-token' }))
})


test('completes registration using the email link token and a new password', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { status: 200 })
  }
  const result = await completeRegistration('link-token', 'new-passphrase')
  assert.equal(result.status, 200)
  assert.equal(requests[1].path, '/api/auth/signup/complete/')
  assert.equal(requests[1].init?.body, JSON.stringify({ token: 'link-token', password: 'new-passphrase' }))
})

test('requests and completes account setup using CSRF-protected claim endpoints', async () => {
  const { requestClaim, completeClaim } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { status: 200 })
  }
  assert.equal((await requestClaim('owner@example.test')).status, 200)
  assert.equal(requests[1].path, '/api/auth/claim/request/')
  assert.equal(requests[1].init?.body, JSON.stringify({ email: 'owner@example.test' }))
  assert.equal((await completeClaim('claim-token', 'new-passphrase')).status, 200)
  assert.equal(requests[3].path, '/api/auth/claim/complete/')
  assert.equal(requests[3].init?.body, JSON.stringify({ token: 'claim-token', password: 'new-passphrase' }))
})

test('reads an authenticator setup key and enables the factor using CSRF', async () => {
  const { activateTotp, getTotpSetup } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (init?.method === 'POST') return json(200, { data: {}, meta: { is_authenticated: true } })
    return json(404, { meta: { secret: 'EXAMPLESETUPKEY', totp_url: 'otpauth://totp/Example?secret=EXAMPLESETUPKEY' } })
  }
  assert.deepEqual(await getTotpSetup(), {
    status: 404, secret: 'EXAMPLESETUPKEY',
    totpUrl: 'otpauth://totp/Example?secret=EXAMPLESETUPKEY',
  })
  assert.equal((await activateTotp('123456')).status, 200)
  assert.equal(requests[2].path, '/api/auth/totp/')
  assert.equal(requests[2].init?.body, JSON.stringify({ code: '123456' }))
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('retrieves the recovery-code count and uses CSRF to generate new codes', async () => {
  const { generateRecoveryCodes, getRecoveryCodes } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (init?.method === 'POST') return json(200, { codes: ['code-one', 'code-two'] })
    return json(200, { remaining: 3 })
  }
  assert.equal((await getRecoveryCodes()).data.remaining, 3)
  assert.deepEqual((await generateRecoveryCodes()).data.codes, ['code-one', 'code-two'])
  assert.equal(requests[2].path, '/api/auth/recovery-codes/')
  assert.equal(requests[2].init?.method, 'POST')
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('uses the protected account API with pagination and CSRF on account changes', async () => {
  const { createManagedAccount, getManagedAccounts, updateManagedAccount } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (!init?.method) return json(200, { accounts: [], next_offset: null })
    return json(init.method === 'POST' ? 201 : 200, { id: 'account-id' })
  }
  assert.equal((await getManagedAccounts(50)).status, 200)
  assert.equal(requests[0].path, '/api/auth/accounts/?offset=50')
  assert.equal((await createManagedAccount('new@example.test', 'name')).status, 201)
  assert.equal(requests[2].init?.body, JSON.stringify({ email: 'new@example.test', username: 'name' }))
  await updateManagedAccount('account-id', { state: 'suspended' })
  assert.equal(requests[4].path, '/api/auth/accounts/account-id/')
  assert.equal(requests[4].init?.method, 'PATCH')
  assert.equal((requests[4].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('loads and replaces account roles through protected endpoints', async () => {
  const { getAccountRoles, getRolePage, setAccountRoles } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    if (path.endsWith('csrf/')) return json(200, { csrfToken: 'token' })
    if (path.includes('/roles/?')) return json(200, { roles: [{ id: 5, name: 'Example' }], next_id: null })
    return json(200, { roles: [{ role_id: 5, enabled: true }] })
  }
  assert.equal((await getRolePage(10)).status, 200)
  assert.equal(requests[0].path, '/api/auth/roles/?after_id=10')
  assert.equal((await getAccountRoles('account-id')).status, 200)
  assert.equal(requests[1].path, '/api/auth/accounts/account-id/roles/')
  await setAccountRoles('account-id', [5, 7], [5])
  assert.equal(requests[3].init?.method, 'PUT')
  assert.equal(requests[3].init?.body, JSON.stringify({ role_ids: [5, 7], expected_role_ids: [5] }))
  assert.equal((requests[3].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})


test('authorizes grant changes with CSRF after confirmation', async () => {
  const { authorizeGrantChanges } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { status: 'authorized' })
  }
  assert.equal((await authorizeGrantChanges()).status, 200)
  assert.equal(requests[1].path, '/api/auth/grant-authorization/')
  assert.equal(requests[1].init?.method, 'POST')
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('creates a role through the protected endpoint with CSRF', async () => {
  const { createRole } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(201, { id: 9, name: 'Analyst' })
  }
  assert.equal((await createRole('Analyst', true)).status, 201)
  assert.equal(requests[1].path, '/api/auth/roles/')
  assert.equal(requests[1].init?.method, 'POST')
  assert.equal(requests[1].init?.body, JSON.stringify({ name: 'Analyst', requires_mfa: true }))
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('loads a role and paginated permissions without caching', async () => {
  const { getRole, getPermissions } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    return json(200, {})
  }
  assert.equal((await getRole(7)).status, 200)
  assert.equal((await getPermissions(100)).status, 200)
  assert.equal(requests[0].path, '/api/auth/roles/7/')
  assert.equal(requests[1].path, '/api/auth/permissions/?offset=100')
  assert.equal(requests[0].init?.cache, 'no-store')
  assert.equal(requests[1].init?.cache, 'no-store')
})

test('updates a role with its original values and CSRF protection', async () => {
  const { updateRole } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { name: 'Leads' })
  }
  assert.equal((await updateRole(7, 'Leads', true, { name: 'Manager', requires_mfa: false })).status, 200)
  assert.equal(requests[1].path, '/api/auth/roles/7/')
  assert.equal(requests[1].init?.method, 'PATCH')
  assert.equal(requests[1].init?.body, JSON.stringify({ name: 'Leads', requires_mfa: true, expected: { name: 'Manager', requires_mfa: false } }))
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('deletes a role with reviewed details and CSRF protection', async () => {
  const { deleteRole } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { status: 'deleted' })
  }
  const expected = { name: 'Reviewers', requires_mfa: false, permission_ids: [4] }
  assert.equal((await deleteRole(7, expected)).status, 200)
  assert.equal(requests[1].path, '/api/auth/roles/7/')
  assert.equal(requests[1].init?.method, 'DELETE')
  assert.equal(requests[1].init?.body, JSON.stringify({ expected }))
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('updates role permissions with their original state and CSRF protection', async () => {
  const { updateRolePermissions } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { permission_ids: [3, 4] })
  }
  const expected = { name: 'Contributor', requires_mfa: false, permission_ids: [3] }
  assert.equal((await updateRolePermissions(7, [3, 4], expected)).status, 200)
  assert.equal(requests[1].path, '/api/auth/roles/7/')
  assert.equal(requests[1].init?.method, 'PATCH')
  assert.equal(requests[1].init?.body, JSON.stringify({ permission_ids: [3, 4], expected }))
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('loads and updates superuser status with the reviewed value and CSRF', async () => {
  const { getManagedAccount, setSuperuserAccess } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { is_superuser: false })
  }
  assert.equal((await getManagedAccount('account-id')).status, 200)
  assert.equal(requests[0].path, '/api/auth/accounts/account-id/')
  assert.equal(requests[0].init?.cache, 'no-store')
  assert.equal((await setSuperuserAccess('account-id', true, false)).status, 200)
  assert.equal(requests[2].path, '/api/auth/accounts/account-id/superuser/')
  assert.equal(requests[2].init?.method, 'PUT')
  assert.equal(requests[2].init?.body, JSON.stringify({ is_superuser: true, expected_is_superuser: false }))
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('loads and replaces direct account permissions with CSRF and stale protection', async () => {
  const { getAccountPermissions, setAccountPermissions } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(200, { permission_ids: [3] })
  }
  assert.equal((await getAccountPermissions('account-id')).status, 200)
  assert.equal(requests[0].path, '/api/auth/accounts/account-id/permissions/')
  assert.equal(requests[0].init?.cache, 'no-store')
  assert.equal((await setAccountPermissions('account-id', [3], [])).status, 200)
  assert.equal(requests[2].path, '/api/auth/accounts/account-id/permissions/')
  assert.equal(requests[2].init?.method, 'PUT')
  assert.equal(requests[2].init?.body, JSON.stringify({ permission_ids: [3], expected_permission_ids: [] }))
  assert.equal((requests[2].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('loads security methods without caching', async () => {
  const { getSecurityMethods } = await import('../src/features/auth/api.ts')
  let request: { path: string; init?: RequestInit } | undefined
  globalThis.fetch = async (input, init) => {
    request = { path: String(input), init }
    return json(200, { factors: [{ id: 5, type: 'totp' }] })
  }
  assert.equal((await getSecurityMethods()).status, 200)
  assert.equal(request?.path, '/api/auth/factors/')
  assert.equal(request?.init?.cache, 'no-store')
  assert.equal(request?.init?.credentials, 'same-origin')
})

test('removes only the selected security key with CSRF', async () => {
  const { removeWebAuthn } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input); requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(409, { error: 'last_required_factor' })
  }
  assert.equal((await removeWebAuthn(42)).errorCode, 'last_required_factor')
  assert.equal(requests[1].path, '/api/auth/webauthn/')
  assert.equal(requests[1].init?.method, 'DELETE')
  assert.equal(requests[1].init?.body, JSON.stringify({ authenticators: [42] }))
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})

test('removes an authenticator using a CSRF-protected request', async () => {
  const { removeTotp } = await import('../src/features/auth/api.ts')
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    const path = String(input)
    requests.push({ path, init })
    return path.endsWith('csrf/') ? json(200, { csrfToken: 'token' }) : json(409, { error: 'last_required_factor' })
  }
  const result = await removeTotp()
  assert.equal(result.status, 409)
  assert.equal(result.errorCode, 'last_required_factor')
  assert.equal(requests[1].path, '/api/auth/totp/')
  assert.equal(requests[1].init?.method, 'DELETE')
  assert.equal((requests[1].init?.headers as Record<string, string>)['X-CSRFToken'], 'token')
})
