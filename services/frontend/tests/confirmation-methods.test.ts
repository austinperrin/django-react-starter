import assert from 'node:assert/strict'
import { test } from 'node:test'
import { enrollmentConfirmationMethods } from '../src/features/auth/confirmationMethods.ts'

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
