import { useState } from 'react'
import type { FormEvent } from 'react'
import { AcademicSelect } from './StudentForm'
import { monthDate, rupees } from './billingApi'
import type { BillingApi, BillingSetup, BillingStudent, FeeRule, Revision } from './billingApi'

export type Operation = (action: () => Promise<void>, message?: string) => Promise<boolean>

export function StudentPicker({ api, onSelect }: {
  api: BillingApi; onSelect: (student: BillingStudent) => void
}) {
  const [term, setTerm] = useState('')
  const [result, setResult] = useState<Awaited<ReturnType<BillingApi['lookup']>>>()
  const [page, setPage] = useState(1)
  const [submitted, setSubmitted] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function search(query: string, nextPage: number) {
    setBusy(true)
    setError('')
    try {
      setResult(await api.lookup(query, nextPage))
      setPage(nextPage)
      setSubmitted(query)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Student lookup failed.')
    } finally {
      setBusy(false)
    }
  }

  return <div>
    <div className="filter-actions">
      <label>Find a student<input type="search" maxLength={160} value={term}
        onChange={event => setTerm(event.target.value)}
        onKeyDown={event => {
          if (event.key === 'Enter') { event.preventDefault(); if (!busy) void search(term.trim(), 1) }
        }} /></label>
      <button className="quiet bordered" type="button" disabled={busy}
        onClick={() => void search(term.trim(), 1)}>{busy ? 'Searching…' : 'Find student'}</button>
    </div>
    {error && <p role="alert">{error}</p>}
    {result && (!result.count ? <p>No matching students.</p> : <>
      <ul className="catalog-list">{result.results.map(item => <li key={item.id}>
        <span>{item.full_name}<small>{item.code}{item.archived_at ? ' · Archived' : ''}</small></span>
        <button className="quiet bordered" type="button" onClick={() => { onSelect(item); setResult(undefined) }}>Select</button>
      </li>)}</ul>
      <div className="filter-actions">
        <button className="quiet" type="button" disabled={busy || !result.previous}
          onClick={() => void search(submitted, page - 1)}>Previous students</button>
        <button className="quiet" type="button" disabled={busy || !result.next}
          onClick={() => void search(submitted, page + 1)}>Next students</button>
      </div>
    </>)}
  </div>
}

export function BillingRules({ api, setup, rules, refresh, perform, busy }: {
  api: BillingApi; setup: BillingSetup; rules: FeeRule[]; refresh: () => Promise<void>; perform: Operation; busy: boolean
}) {
  const [editing, setEditing] = useState<FeeRule | 'new'>()
  const [history, setHistory] = useState<{ name: string; rows: Revision[] }>()
  const [selectedStudent, setSelectedStudent] = useState<BillingStudent>()
  const [removeStudent, setRemoveStudent] = useState(false)
  const current = typeof editing === 'object' ? editing : undefined
  const standards = setup.standards.map((name, id) => ({ id, name }))

  function open(rule: FeeRule | 'new') {
    setSelectedStudent(undefined)
    setRemoveStudent(false)
    setEditing(rule)
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const value = (name: string) => String(fields.get(name) ?? '').trim()
    if (await perform(async () => {
      await api.saveRule({
        name: value('name'), kind: value('kind'), amount: value('amount'),
        starts_on: monthDate(value('starts_on')), ends_before: monthDate(value('ends_before')),
        due_day: value('due_day'), board: value('board') || null, medium: value('medium') || null,
        batch: value('batch') || null, student: selectedStudent?.id ?? (removeStudent ? null : current?.student ?? null),
        standard_from: value('standard_from') || null, standard_to: value('standard_to') || null,
        academic_year: value('academic_year'), enabled: fields.has('enabled'),
      }, current?.id)
      await refresh()
    }, 'Fee rule saved.')) setEditing(undefined)
  }

  return <section className="panel">
    <div className="panel-header"><h2>Fee structures</h2>
      <button type="button" className="primary" disabled={busy} onClick={() => open('new')}>Add fee rule</button>
    </div>
    {editing && <form className="student-form" key={current?.id ?? 'new'} onSubmit={save}>
      <fieldset disabled={busy}><legend>{current ? 'Edit fee rule' : 'New fee rule'}</legend>
        <div className="field-grid">
          <label>Rule name<input name="name" required maxLength={100} defaultValue={current?.name} /></label>
          <AcademicSelect label="Charge type" name="kind" required value={current?.kind ?? 'monthly'}
            options={[{ id: 'monthly', name: 'Monthly' }, { id: 'one_time', name: 'One-time' }]} />
          <label>Fee amount<input name="amount" type="number" min="0" step="0.01" required defaultValue={current?.amount} /></label>
          <label>Starts in<input name="starts_on" type="month" required defaultValue={current?.starts_on.slice(0, 7)} /></label>
          <label>Ends before<input name="ends_before" type="month" defaultValue={current?.ends_before?.slice(0, 7)} /></label>
          <label>Due day<input name="due_day" type="number" min="1" max="31" required defaultValue={current?.due_day ?? 10} /></label>
          <label>Academic year<input name="academic_year" maxLength={9} placeholder="2026-2027" defaultValue={current?.academic_year} /></label>
          <AcademicSelect label="First standard" name="standard_from" options={standards} value={current?.standard_from ?? undefined} />
          <AcademicSelect label="Last standard" name="standard_to" options={standards} value={current?.standard_to ?? undefined} />
          <AcademicSelect label="Fee board" name="board" options={setup.options.filter(item => item.kind === 'board')} value={current?.board ?? undefined} />
          <AcademicSelect label="Fee medium" name="medium" options={setup.options.filter(item => item.kind === 'medium')} value={current?.medium ?? undefined} />
          <AcademicSelect label="Fee batch" name="batch" options={setup.batches} value={current?.batch ?? undefined} />
        </div>
        <label className="checkbox"><input type="checkbox" name="enabled" defaultChecked={current?.enabled ?? true} />Active rule</label>
        <p>{selectedStudent ? 'Student override · ' + selectedStudent.full_name : current?.student && !removeStudent ? 'Individual student override' : 'Applies to all eligible students'}</p>
        {(selectedStudent || current?.student && !removeStudent) && <button className="quiet bordered" type="button" onClick={() => {
          setSelectedStudent(undefined); setRemoveStudent(true)
        }}>Clear student override</button>}
        <StudentPicker api={api} onSelect={student => { if (!student.archived_at) setSelectedStudent(student) }} />
      </fieldset>
      <div className="filter-actions">
        <button className="primary" disabled={busy}>Save fee rule</button>
        <button className="quiet bordered" type="button" disabled={busy} onClick={() => setEditing(undefined)}>Cancel</button>
      </div>
    </form>}
    <ul className="catalog-list">{rules.map(rule => <li key={rule.id}>
      <span>{rule.name}<small>{rupees(rule.amount)} · {rule.kind === 'monthly' ? 'Monthly' : 'One-time'} · {rule.enabled ? 'Active' : 'Inactive'} · From {rule.starts_on.slice(0, 7)}</small></span>
      <div className="filter-actions">
        <button className="quiet bordered" type="button" disabled={busy} onClick={() => open(rule)}>Edit</button>
        <button className="quiet bordered" type="button" disabled={busy} onClick={() => void perform(async () => {
          setHistory({ name: rule.name, rows: await api.revisions(rule.id) })
        })}>Revisions</button>
      </div>
    </li>)}</ul>
    {history && <div className="student-guardians"><h3>{history.name} revisions</h3>
      {!history.rows.length && <p>This seeded rule has no edits yet.</p>}
      <ul className="catalog-list">{history.rows.map(row => <li key={row.id}>
        <span>{row.snapshot.name}<small>{new Date(row.created_at).toLocaleString()} · {row.snapshot.starts_on.slice(0, 7)}</small></span>
        <span>{rupees(row.snapshot.amount)} · {row.snapshot.enabled ? 'Active' : 'Inactive'}</span>
      </li>)}</ul>
      <button className="quiet bordered" type="button" onClick={() => setHistory(undefined)}>Close revisions</button>
    </div>}
  </section>
}
