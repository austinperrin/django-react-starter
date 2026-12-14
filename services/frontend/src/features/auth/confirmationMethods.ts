import { getRecoveryCodes, getSecurityMethods } from './api.ts'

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

export function factorConfirmationMethods(methods: ConfirmationMethod[]): ConfirmationMethod[] {
  return methods.filter((method) => method !== 'password')
}
export function availableRecoveryCodes(data: Record<string, unknown>): number {
  if (typeof data.remaining !== 'number' || !Number.isSafeInteger(data.remaining) ||
      data.remaining < 0 || typeof data.locked !== 'boolean') {
    throw new Error('Recovery status unavailable')
  }
  return data.locked ? 0 : data.remaining
}

export async function loadConfirmationMethods(): Promise<ConfirmationMethod[]> {
  const result = await getSecurityMethods()
  if (result.status !== 200 || !Array.isArray(result.data.factors)) throw new Error('Confirmation methods unavailable')
  const methods = result.data.factors.map((item: unknown): SecurityMethodAvailability => {
    if (!item || typeof item !== 'object' || Array.isArray(item)) throw new Error('Invalid security method')
    const row = item as Record<string, unknown>
    if (typeof row.type !== 'string' || typeof row.available !== 'boolean') throw new Error('Invalid security method')
    return { type: row.type, available: row.available }
  })
  if (methods.length === 0) return ['password']
  const recovery = await getRecoveryCodes()
  if (recovery.status !== 200) throw new Error('Recovery status unavailable')
  return enrollmentConfirmationMethods(methods, availableRecoveryCodes(recovery.data))
}
