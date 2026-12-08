import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import type { Workspace } from './api'
import { canEditCentre } from './roles'
import { AcademicSelect } from './StudentForm'
import { downloadFile } from './studentApi'
import { billingApi, monthDate, rupees } from './billingApi'
import type { BillingApi, BillingSetup, BillingStudent, FeeRule, Run } from './billingApi'
import { BillingRules, StudentPicker } from './BillingRules'
import type { Operation } from './BillingRules'
import { BillingLedger } from './BillingLedger'

type Tab = 'pending' | 'ledger' | 'runs' | 'rules'
const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Billing request failed.'

function PendingFees({ api, setup, perform, busy, select }: {
  api: BillingApi; setup: BillingSetup; perform: Operation; busy: boolean; select: (student: BillingStudent) => void
}) {
  const [filters, setFilters] = useState<object>({})
  const [page, setPage] = useState(1)
  const [results, setResults] = useState<Awaited<ReturnType<BillingApi['pending']>>>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setResults(undefined)
    setError('')
    api.pending(filters, page).then(data => { if (active) setResults(data) })
      .catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [api, filters, page])

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const values = Object.fromEntries([...fields].filter(([, value]) => Boolean(value)))
    if (values.period) values.period = monthDate(String(values.period))!
    if (values.overdue) values.overdue = 'true'
    setPage(1)
    setFilters(values)
  }

  return <section className="panel">
    <div className="panel-header"><h2>Pending fees</h2>
      <div className="filter-actions">{['csv', 'xlsx'].map(ext => <button key={ext} type="button"
        className="quiet bordered" disabled={busy || !results} onClick={() => void perform(async () => {
          downloadFile(await api.exportPending(ext, filters), 'pending-fees.' + ext)
        })}>{ext === 'csv' ? 'Export CSV' : 'Export Excel'}</button>)}</div>
    </div>
    <form onSubmit={search} className="student-filters">
      <div className="field-grid">
        <label>Search pending fees<input name="q" placeholder="Name, student ID or phone" maxLength={160} /></label>
        <label>Billing month<input name="period" type="month" /></label>
        <label>Due date from<input name="due_after" type="date" /></label>
        <label>Due date through<input name="due_before" type="date" /></label>
        <AcademicSelect label="Standard filter" name="standard" options={setup.standards.map(id => ({ id, name: id }))} />
        <AcademicSelect label="Batch filter" name="batch" options={setup.batches} />
      </div>
      <div className="filter-actions">
        <label className="checkbox"><input name="overdue" type="checkbox" />Overdue only</label>
        <button className="quiet bordered">Apply filters</button>
      </div>
    </form>
    {!results && !error && <p role="status">Loading pending fees…</p>}
    {error && <p className="feedback error" role="alert">{error}</p>}
    {results && <>
      <p><strong>{rupees(results.total_outstanding)}</strong> outstanding for these filters</p>
      {!results.count && <p>No unpaid bills match these filters.</p>}
      <ul className="roster-list">{results.results.map(row => <li key={row.student + row.period}>
        <div><button type="button" className="student-name"
          onClick={() => select({ id: row.student, full_name: row.name, code: row.code })}>{row.name}</button>
          <small>{row.code} · {row.standard} · {row.batch}</small><small>{row.phone}</small></div>
        <span>{row.period.slice(0, 7)}<small>{row.overdue ? 'Overdue' : 'Due'} {row.due_on}</small></span>
        <span>{rupees(row.outstanding)}<small>{rupees(row.previous_balance)} earlier</small></span>
      </li>)}</ul>
      <nav className="pagination" aria-label="Pending fee pages">
        <button className="quiet bordered" type="button" disabled={!results.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <p>Page {page} · {results.count} unpaid bills</p>
        <button className="quiet bordered" type="button" disabled={!results.next} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </>}
  </section>
}

function BillingRuns({ api, perform, busy }: { api: BillingApi; perform: Operation; busy: boolean }) {
  const [runs, setRuns] = useState<Run[]>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api.runs().then(data => { if (active) setRuns(data) })
      .catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [api])

  async function run(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    await perform(async () => {
      await api.generate({ period: monthDate(String(fields.get('period'))),
        due_day: fields.get('due_day') || null, academic_year: fields.get('academic_year') })
      setRuns(await api.runs())
    }, 'Monthly billing run completed.')
  }

  return <section className="panel"><h2>Monthly billing</h2>
    <form onSubmit={run} className="student-form">
      <fieldset disabled={busy}><legend>Generate bills for active students</legend>
        <div className="field-grid">
          <label>Billing month<input name="period" type="month" required /></label>
          <label>Override due day<input name="due_day" type="number" min="1" max="31" /></label>
          <label>Academic year override<input name="academic_year" placeholder="2026-2027" maxLength={9} /></label>
        </div>
        <button className="primary">Generate bills</button>
      </fieldset>
    </form>
    <section className="student-guardians"><h3>Generation history</h3>
      {error && <p className="feedback error" role="alert">{error}</p>}
      {!runs && !error && <p role="status">Loading billing runs…</p>}
      {runs?.length === 0 && <p>No billing runs recorded.</p>}
      <ul className="catalog-list">{runs?.map(item => <li key={item.id}>
        <span>{item.period.slice(0, 7)} · {item.academic_year}<small>{new Date(item.created_at).toLocaleString()}</small></span>
        <span>{item.created} created · {item.existing} existing · {item.unpriced} without a rule</span>
      </li>)}</ul>
    </section>
  </section>
}

export function BillingWorkspace({ centre, initialStudent }: { centre: Workspace; initialStudent?: BillingStudent }) {
  const api = useMemo(() => billingApi(centre.id), [centre.id])
  const manager = canEditCentre(centre.role)
  const [tab, setTab] = useState<Tab>(initialStudent ? 'ledger' : 'pending')
  const [student, setStudent] = useState(initialStudent)
  const [setup, setSetup] = useState<BillingSetup>()
  const [rules, setRules] = useState<FeeRule[]>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    api.setup().then(data => { if (active) setSetup(data) })
      .catch(err => { if (active) setError(errorMessage(err)) })
    return () => { active = false }
  }, [api])

  const perform: Operation = async (action, message = '') => {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
      setNotice(message)
      return true
    } catch (err) {
      setError(errorMessage(err))
      return false
    } finally {
      setBusy(false)
    }
  }

  function select(item: BillingStudent) {
    setStudent(item)
    setTab('ledger')
  }

  function show(next: Tab) {
    setNotice('')
    setError('')
    setTab(next)
    if (next === 'rules') void perform(async () => setRules(await api.rules()))
  }

  return <div className="students-workspace">
    <div className="student-toolbar">
      {([['pending', 'Pending fees'], ['ledger', 'Student ledger'], ['runs', 'Monthly billing'],
        ...(manager ? [['rules', 'Fee structures']] : [])] as [Tab, string][]).map(([id, label]) =>
        <button key={id} type="button" className={'quiet bordered' + (tab === id ? ' selected' : '')}
          disabled={busy} onClick={() => show(id)}>{label}</button>)}
    </div>
    {error && <p className="feedback error" role="alert">{error}</p>}
    {notice && <p className="feedback success" role="status">{notice}</p>}
    {tab === 'pending' && (setup ? <PendingFees api={api} setup={setup} perform={perform} busy={busy} select={select} /> : !error && <p role="status">Loading billing filters…</p>)}
    {tab === 'ledger' && <>
      <section className="panel"><h2>Find a student ledger</h2><StudentPicker api={api} onSelect={select} /></section>
      {student && <BillingLedger key={student.id} api={api} student={student} methods={setup?.payment_methods} manager={manager} busy={busy} perform={perform} />}
    </>}
    {tab === 'runs' && <BillingRuns api={api} perform={perform} busy={busy} />}
    {tab === 'rules' && manager && setup && rules && <BillingRules api={api} setup={setup} rules={rules}
      refresh={async () => setRules(await api.rules())} perform={perform} busy={busy} />}
  </div>
}
