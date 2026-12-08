import { describe, expect, it } from 'vitest'
import { canEditCentre } from './roles'

describe('centre editing controls', () => {
  it.each(['super_admin', 'administrator'] as const)('allows %s', role => {
    expect(canEditCentre(role)).toBe(true)
  })
  it.each(['teacher', 'accountant'] as const)('restricts %s', role => {
    expect(canEditCentre(role)).toBe(false)
  })
})
