import { expect, it } from 'vitest'
import { stateLabels } from './notificationApi'

it('keeps opening, staff reporting and confirmed delivery separate', () => {
  expect(Object.values(stateLabels)).toEqual(['Prepared', 'WhatsApp opened', 'Manually reported sent', 'Delivery confirmed'])
})
