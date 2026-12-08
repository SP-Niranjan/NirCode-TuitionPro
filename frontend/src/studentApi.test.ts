import { describe, expect, it } from 'vitest'
import { studentQuery } from './studentApi'

describe('student search parameters', () => {
  it('encodes search, keeps selected filters and omits blank fields', () => {
    const form = new FormData()
    form.set('q', ' +91 5550001234 ')
    form.set('standard', 'LKG')
    form.set('batch', '')
    const query = new URLSearchParams(studentQuery(form, false))
    expect(Object.fromEntries(query)).toEqual({ q: '+91 5550001234', standard: 'LKG' })
  })

  it('requires an explicit archived filter', () => {
    expect(studentQuery(new FormData(), false)).toBe('')
    expect(studentQuery(new FormData(), true)).toBe('archived=true')
  })
})
