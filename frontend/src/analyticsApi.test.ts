import { expect, it } from 'vitest'
import { reportFilters } from './analyticsApi'
import { rupees } from './billingApi'

it('keeps report month and secure search values intact without adding empty filters', () => {
  const fields = new FormData()
  fields.set('month', '2026-12')
  fields.set('q', '  Synthetic & Learner ')
  fields.set('batch', '')
  expect(reportFilters(fields)).toEqual({ month: '2026-12-01', q: 'Synthetic & Learner' })
})

it('preserves the display of exact signed monetary strings', () => {
  expect(rupees('-100001.25')).toBe('₹-1,00,001.25')
  expect(rupees('1234567890123456.07').endsWith('.07')).toBe(true)
})
