import assert from 'node:assert/strict'
import { afterEach, test } from 'node:test'
import { enrollmentConfirmationMethods, factorConfirmationMethods, loadConfirmationMethods } from '../src/features/auth/confirmationMethods.ts'

const originalFetch = globalThis.fetch
afterEach(() => { globalThis.fetch = originalFetch })

test('selects password only when no security method is enrolled', () => {
  assert.deepEqual(enrollmentConfirmationMethods([], 0), ['password'])
})

test('offers enrolled usable methods and existing recovery codes', () => {
  assert.deepEqual(enrollmentConfirmationMethods([{ type: 'webauthn', available: true }], 0), ['webauthn'])
  assert.deepEqual(enrollmentConfirmationMethods([
    { type: 'totp', available: true }, { type: 'webauthn', available: true },
  ], 2), ['totp', 'webauthn', 'recovery'])
})

test('does not offer a disabled method or password as an MFA fallback', () => {
  assert.deepEqual(enrollmentConfirmationMethods([{ type: 'totp', available: false }], 2), ['recovery'])
  assert.deepEqual(enrollmentConfirmationMethods([{ type: 'totp', available: false }], 0), [])
})

test('factor changes never offer password as the required factor', () => {
  assert.deepEqual(factorConfirmationMethods(['password']), [])
  assert.deepEqual(factorConfirmationMethods(['webauthn', 'recovery']), ['webauthn', 'recovery'])
})

test('loads a fresh list and recovery status for an enrolled account', async () => {
  const paths: string[] = []
  globalThis.fetch = async (input) => {
    const path = String(input); paths.push(path)
    return path.endsWith('factors/')
      ? Response.json({ factors: [{ type: 'totp', available: false }, { type: 'webauthn', available: true }] })
      : Response.json({ remaining: 1, locked: false })
  }
  assert.deepEqual(await loadConfirmationMethods(), ['webauthn', 'recovery'])
  assert.deepEqual(paths, ['/api/auth/factors/', '/api/auth/recovery-codes/'])
})

test('does not offer locked recovery codes even when unused codes remain', async () => {
  globalThis.fetch = async (input) => String(input).endsWith('factors/')
    ? Response.json({ factors: [{ type: 'webauthn', available: true }] })
    : Response.json({ remaining: 5, locked: true })
  assert.deepEqual(await loadConfirmationMethods(), ['webauthn'])
})

test('fails closed if availability or recovery status cannot be loaded', async () => {
  globalThis.fetch = async (input) => String(input).endsWith('factors/')
    ? Response.json({ factors: [{ type: 'totp', available: true }] })
    : Response.json({ error: 'unavailable' }, { status: 401 })
  await assert.rejects(loadConfirmationMethods(), /Recovery status unavailable/)
  globalThis.fetch = async () => Response.json({ factors: [{ type: 'totp' }] })
  await assert.rejects(loadConfirmationMethods(), /Invalid security method/)
  globalThis.fetch = async (input) => String(input).endsWith('factors/')
    ? Response.json({ factors: [{ type: 'totp', available: true }] })
    : Response.json({ remaining: 1 })
  await assert.rejects(loadConfirmationMethods(), /Recovery status unavailable/)
})

test('loads password confirmation without requesting recovery status for an unenrolled account', async () => {
  let requests = 0
  globalThis.fetch = async () => { requests += 1; return Response.json({ factors: [] }) }
  assert.deepEqual(await loadConfirmationMethods(), ['password'])
  assert.equal(requests, 1)
})
