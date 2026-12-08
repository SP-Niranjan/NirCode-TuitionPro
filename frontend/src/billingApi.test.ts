import { expect, it } from 'vitest'
import { monthDate, rupees } from './billingApi'

it('uses first-of-month ISO dates without time zone conversions', () => {
  expect(monthDate('2027-02')).toBe('2027-02-01')
  expect(monthDate('')).toBeNull()
})

it('formats rupee amounts and preserves paise', () => {
  expect(rupees('100000.05')).toBe('₹1,00,000.05')
})
