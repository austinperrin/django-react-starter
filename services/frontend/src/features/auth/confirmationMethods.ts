export type ConfirmationMethod = 'password' | 'totp' | 'webauthn' | 'recovery'
export type SecurityMethodAvailability = { type: string; available: boolean }

export function enrollmentConfirmationMethods(
  methods: SecurityMethodAvailability[], remainingRecoveryCodes: number,
): ConfirmationMethod[] {
  if (methods.length === 0) return ['password']
  const options: ConfirmationMethod[] = []
  if (methods.some((method) => method.type === 'totp' && method.available)) options.push('totp')
  if (methods.some((method) => method.type === 'webauthn' && method.available)) options.push('webauthn')
  if (remainingRecoveryCodes > 0) options.push('recovery')
  return options
}
