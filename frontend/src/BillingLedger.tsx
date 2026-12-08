import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { AcademicSelect } from './StudentForm'
import { monthDate, paymentMethods, rupees } from './billingApi'
import type { Bill, BillingApi, BillingStudent, Ledger, Payment } from './billingApi'
import type { Operation } from './BillingRules'

const methodName = (method: string) => paymentMethods[method as keyof typeof paymentMethods] ?? method

export function BillingLedger({ api, student, methods, manager, busy, perform }: {
  api: BillingApi; student: BillingStudent; methods?: string[]; manager: boolean; busy: boolean; perform: Operation
}) {
  const [ledger, setLedger] = useState<Ledger>()
  const [billsPage, setBillsPage] = useState(1)
  const [paymentsPage, setPaymentsPage] = useState(1)
  const [error, setError] = useState('')
  const [month, setMonth] = useState('')
  const [posting, setPosting] = useState(false)
  const [adjusting, setAdjusting] = useState<Bill>()
  const [reversing, setReversing] = useState<Payment>()
  const [confirmation, setConfirmation] = useState<Payment>()
  const requestId = useRef('')

  useEffect(() => {
    let active = true
    api.ledger(student.id, month, billsPage, paymentsPage).then(data => { if (active) { setLedger(data); setError('') } })
      .catch(err => { if (active) setError(err instanceof Error ? err.message : 'Could not load billing history.') })
    return () => { active = false }
  }, [api, student.id, month, billsPage, paymentsPage])

  const refresh = async () => setLedger(await api.ledger(student.id, month, billsPage, paymentsPage))

  async function pay(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const values = Object.fromEntries(fields)
    requestId.current ||= crypto.randomUUID()
    await perform(async () => {
      const result = await api.pay(student.id, {
        ...values, billing_period: monthDate(String(values.billing_period || '')), request_id: requestId.current,
      })
      setConfirmation(result)
      requestId.current = ''
      setPosting(false)
      await refresh()
    }, 'Payment recorded.')
  }

  async function adjust(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!adjusting) return
    const values = Object.fromEntries(new FormData(event.currentTarget))
    await perform(async () => {
      await api.adjust(student.id, adjusting.id, values)
      setAdjusting(undefined)
      await refresh()
    }, 'Adjustment recorded.')
  }

  async function reverse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!reversing) return
    const reason = String(new FormData(event.currentTarget).get('reason') || '').trim()
    if (!window.confirm('Reverse this payment? Its history will be retained.')) return
    await perform(async () => {
      await api.reverse(student.id, reversing.id, reason)
      setReversing(undefined)
      setConfirmation(undefined)
      await refresh()
    }, 'Payment reversed.')
  }

  return <section className="panel billing-ledger">
    <div className="panel-header">
      <div><h2>{student.full_name}</h2><p>{student.code}{student.archived_at && ' · Archived'}</p></div>
      <button type="button" className="primary" disabled={busy} onClick={() => setPosting(!posting)}>Record payment</button>
    </div>
    {!ledger && !error && <p role="status">Loading student ledger…</p>}
    {error && <p className="feedback error" role="alert">{error}</p>}
    {ledger && <dl className="details">
      <div><dt>Outstanding</dt><dd>{rupees(ledger.outstanding)}</dd></div>
      <div><dt>Unapplied credit</dt><dd>{rupees(ledger.credit)}</dd></div>
    </dl>}
    {posting && <form onSubmit={pay} className="student-form">
      <fieldset disabled={busy}><legend>Record payment</legend>
        <div className="field-grid">
          <label>Amount received<input name="amount" type="number" min="0.01" step="0.01" required /></label>
          <label>Payment date<input name="paid_on" type="date" required /></label>
          <AcademicSelect label="Payment method" name="method" required value={methods?.[0] ?? "cash"}
            options={Object.entries(paymentMethods).filter(([id]) => !methods || methods.includes(id)).map(([id, name]) => ({ id, name }))} />
          <label>Preferred billing month<input name="billing_period" type="month" /></label>
          <label>Transaction reference<input name="external_ref" maxLength={120} /></label>
          <label>Payment remarks<input name="remarks" maxLength={240} /></label>
        </div>
        <button className="primary" disabled={busy}>Confirm payment</button>
      </fieldset>
    </form>}
    {confirmation && <div className="feedback success">
      <h3>Payment confirmation</h3>
      <p>{confirmation.receipt}</p>
      <p>{rupees(confirmation.amount)} received · {rupees(confirmation.outstanding_after)} outstanding at recording</p>
      <button type="button" className="quiet" onClick={() => setConfirmation(undefined)}>Close confirmation</button>
    </div>}
    {ledger && <>
      <section className="student-guardians">
        <h3>Monthly bills</h3>
        {!ledger.bills.length && <p>No monthly bills have been generated.</p>}
        <ul className="catalog-list">{ledger.bills.map(bill => <li key={bill.id}>
          <div><strong>{bill.period.slice(0, 7)}</strong><small>Due {bill.due_on} · Total {rupees(bill.total)} · Paid {rupees(bill.paid)}</small>
            <details><summary>Charges and adjustments</summary>
              <ul>{bill.charges.map((charge, index) => <li key={index}>{charge.description} · {rupees(charge.amount)}</li>)}</ul>
              <ul>{bill.adjustments.map(item => <li key={item.id}>{item.kind} · {rupees(item.amount)} · {item.reason}</li>)}</ul>
            </details>
          </div>
          <div className="billing-actions"><strong>{rupees(bill.outstanding)} due</strong>
            {manager && <button type="button" className="quiet bordered" disabled={busy}
              onClick={() => setAdjusting(bill)}>Adjust bill</button>}
          </div>
        </li>)}</ul>
        {(ledger.bills_paging.previous || ledger.bills_paging.next) && <nav className="pagination" aria-label="Bill pages">
          <button type="button" className="quiet bordered" disabled={!ledger.bills_paging.previous || busy} onClick={() => setBillsPage(page => page - 1)}>Previous bills</button>
          <button type="button" className="quiet bordered" disabled={!ledger.bills_paging.next || busy} onClick={() => setBillsPage(page => page + 1)}>Next bills</button>
        </nav>}
      </section>
      {adjusting && <form onSubmit={adjust} className="student-form">
        <fieldset disabled={busy}><legend>Adjust {adjusting.period.slice(0, 7)} bill</legend>
          <div className="field-grid">
            <AcademicSelect label="Adjustment type" name="kind" required value="discount"
              options={[{ id: 'discount', name: 'Discount' }, { id: 'concession', name: 'Concession' }, { id: 'charge', name: 'Additional charge' }]} />
            <label>Adjustment amount<input name="amount" type="number" min="0.01" step="0.01" required /></label>
            <label>Adjustment reason<input name="reason" required maxLength={240} /></label>
          </div>
          <div className="filter-actions"><button className="primary">Save adjustment</button>
            <button type="button" className="quiet bordered" onClick={() => setAdjusting(undefined)}>Cancel</button></div>
        </fieldset>
      </form>}
      <section className="student-guardians">
        <div className="panel-header"><h3>Payment history</h3>
          <label>Payment history month<input type="month" value={month} disabled={busy} onChange={event => { setMonth(event.target.value); setPaymentsPage(1) }} /></label>
        </div>
        {!ledger.payments.length && <p>No payments for this selection.</p>}
        <ul className="catalog-list">{ledger.payments.map(payment => <li key={payment.id}>
          <div><strong>{rupees(payment.amount)} · {methodName(payment.method)}</strong>
            <small>{payment.paid_on} · {payment.receipt}</small>
            {payment.external_ref && <small>Transaction reference {payment.external_ref}</small>}
            {payment.remarks && <small>{payment.remarks}</small>}
            {payment.reversed_at ? <small>Reversed · {payment.reversal_reason}</small> :
              <small>{rupees(payment.unapplied)} credit remaining</small>}
            {!!payment.allocations.length && <details><summary>{payment.reversed_at ? 'Original bill allocations' : 'Bill allocations'}</summary>
              <ul>{payment.allocations.map((row, index) => <li key={index}>{row.period.slice(0, 7)} · {rupees(row.amount)}</li>)}</ul>
            </details>}
          </div>
          {manager && !payment.reversed_at && <button type="button" className="quiet bordered" disabled={busy}
            onClick={() => setReversing(payment)}>Reverse payment</button>}
        </li>)}</ul>
        {(ledger.payments_paging.previous || ledger.payments_paging.next) && <nav className="pagination" aria-label="Payment pages">
          <button type="button" className="quiet bordered" disabled={!ledger.payments_paging.previous || busy} onClick={() => setPaymentsPage(page => page - 1)}>Previous payments</button>
          <button type="button" className="quiet bordered" disabled={!ledger.payments_paging.next || busy} onClick={() => setPaymentsPage(page => page + 1)}>Next payments</button>
        </nav>}
      </section>
    </>}
    {reversing && <form onSubmit={reverse} className="student-form">
      <fieldset disabled={busy}><legend>Reverse {reversing.receipt}</legend>
        <label>Reversal reason<input name="reason" required maxLength={240} /></label>
        <div className="filter-actions"><button className="primary">Confirm reversal</button>
          <button type="button" className="quiet bordered" onClick={() => setReversing(undefined)}>Cancel</button></div>
      </fieldset>
    </form>}
  </section>
}
