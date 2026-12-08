import { authorizedResponse, request } from './api'
import type { Catalog } from './studentApi'

export type FeeRule = {
  id: number; name: string; kind: 'monthly' | 'one_time'; amount: string
  starts_on: string; ends_before: string | null; due_day: number
  standard_from: number | null; standard_to: number | null; board: number | null
  medium: number | null; batch: number | null; student: string | null
  academic_year: string; enabled: boolean
}
export type Revision = { id: number; snapshot: FeeRule; created_at: string }
export type Run = {
  id: number; period: string; academic_year: string; due_day: number | null; created: number
  existing: number; unpriced: number; created_at: string
}
export type BillingStudent = { id: string; full_name: string; code: string; archived_at?: string | null }
export type Pending = {
  student: string; code: string; name: string; standard: string; batch: string; phone: string
  period: string; due_on: string; outstanding: string; previous_balance: string; overdue: boolean
}
export type Paginated<T> = { results: T[]; count: number; previous: string | null; next: string | null }
export type Bill = {
  id: number; period: string; due_on: string; base_total: string; total: string; paid: string
  outstanding: string; charges: { description: string; amount: string; kind: string }[]
  adjustments: { id: number; kind: string; amount: string; reason: string }[]
}
export type Payment = {
  id: number; receipt: string; paid_on: string; billing_period: string | null; method: string
  amount: string; unapplied: string; outstanding_after: string; external_ref: string; remarks: string
  reversed_at: string | null; reversal_reason: string; allocations: { period: string; amount: string }[]
}
export type Ledger = { student: { id: string; name: string; code: string }; outstanding: string
  credit: string; bills: Bill[]; payments: Payment[]
  bills_paging: LedgerPage; payments_paging: LedgerPage }
export type LedgerPage = { previous: boolean; next: boolean }

export function monthDate(month: string) {
  return month ? month + '-01' : null
}

const integer = new Intl.NumberFormat('en-IN')
export function rupees(amount: string) {
  const [whole, fractional = ''] = amount.split('.')
  return '₹' + (whole.startsWith('-') ? '-' : '') + integer.format(BigInt(whole.replace(/^-/, ''))) + '.' + fractional.padEnd(2, '0')
}

export const paymentMethods = {
  cash: 'Cash', upi: 'UPI', bank: 'Bank transfer', cheque: 'Cheque',
}

export function billingApi(centre: string) {
  const base = 'centres/' + centre + '/billing/'
  const json = (data: object, method = 'POST') => ({ method, body: JSON.stringify(data) })
  const student = (id: string) => 'students/' + id + '/'
  return {
    setup: () => request<Pick<Catalog, 'options' | 'batches' | 'standards'> & { payment_methods: string[] }>(base + 'setup/'),
    rules: () => request<FeeRule[]>(base + 'rules/'),
    saveRule: (data: object, id?: number) => request<FeeRule>(
      base + 'rules/' + (id ? id + '/' : ''), json(data, id ? 'PATCH' : 'POST')),
    revisions: (id: number) => request<Revision[]>(base + 'rules/' + id + '/'),
    runs: () => request<Run[]>(base + 'runs/'),
    generate: (data: object) => request<Run>(base + 'runs/', json(data)),
    lookup: (q: string, page = 1) => request<Paginated<BillingStudent>>(base + 'students/?page=' + page, json({ q })),
    pending: (data: object, page = 1) => request<Paginated<Pending> & { total_outstanding: string }>(
      base + 'pending/?page=' + page, json(data)),
    exportPending: async (ext: string, data: object) =>
      (await authorizedResponse(base + 'pending/export/' + ext + '/', json(data))).blob(),
    ledger: (id: string, month = '', billsPage = 1, paymentsPage = 1) => {
      const params = new URLSearchParams({ bills_page: String(billsPage), payments_page: String(paymentsPage) })
      if (month) params.set('payment_month', monthDate(month)!)
      return request<Ledger>(base + student(id) + '?' + params)
    },
    pay: (id: string, data: object) => request<Payment>(base + student(id) + 'payments/', json(data)),
    reverse: (id: string, payment: number, reason: string) => request<Payment>(
      base + student(id) + 'payments/' + payment + '/reverse/', json({ reason })),
    adjust: (id: string, bill: number, data: object) => request(
      base + student(id) + 'bills/' + bill + '/adjust/', json(data)),
  }
}

export type BillingApi = ReturnType<typeof billingApi>
export type BillingSetup = Awaited<ReturnType<BillingApi['setup']>>
