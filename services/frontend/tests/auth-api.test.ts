import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import {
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

afterEach(() => {
  globalThis.fetch = originalFetch
})

function json(status: number, body: object): Response {
  return Response.json(body, { status })
}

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

test('submits registration, email verification, and resend with CSRF', async () => {
  const requests: Array<{ path: string; init?: RequestInit }> = []
  globalThis.fetch = async (input, init) => {
    requests.push({ path: String(input), init })
    const path = String(input)
    if (path === '/api/auth/csrf/') return json(200, { csrfToken: 'csrf-tok' })
    if (path === '/api/auth/signup/') {
      return json(401, {
        data: { flows: [{ id: 'verify_email', is_pending: true }] },
        meta: { is_authenticated: false },
      })
    }
    return json(200, { data: { flows: [] }, meta: { is_authenticated: true } })
  }

  const signup = await signUp('new@example.test', 'long-passphrase-value')
  assert.equal(signup.status, 401)
  assert.equal(requests[1].path, '/api/auth/signup/')
  assert.equal(requests[1].init?.body, JSON.stringify({
    email: 'new@example.test',
    password: 'long-passphrase-value',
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
