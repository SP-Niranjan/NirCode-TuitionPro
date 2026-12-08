import { expect, it } from 'vitest'
import { percentageLabel, statusLabel, statuses } from './attendanceApi'

it('renders attendance percentages and distinguishes no eligible sessions from zero attendance', () => {
  expect(percentageLabel(null)).toBe('—')
  expect(percentageLabel('0.00')).toBe('0.00%')
  expect(percentageLabel('66.67')).toBe('66.67%')
})

it('uses the four supported status labels', () => {
  expect(statuses.map(statusLabel)).toEqual(['Present', 'Absent', 'Late', 'Leave'])
})
