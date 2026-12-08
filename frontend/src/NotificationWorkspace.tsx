import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { AcademicSelect } from './StudentForm'
import { rupees } from './billingApi'
import { categories, formFilters, notificationApi, stateLabels } from './notificationApi'
import type { Api, Candidate, Guardian, Notice, Page, Preview, Setup, Template } from './notificationApi'

const message = (error: unknown) => error instanceof Error ? error.message : 'The request failed.'

function Paging<T>({ result, page, change }: { result: Page<T>; page: number; change: (page: number) => void }) {
  return <nav className="pagination" aria-label="Notification pages">
    <button type="button" className="quiet bordered" disabled={!result.previous} onClick={() => change(page - 1)}>Previous</button>
    <span>Page {page} · {result.count} results</span>
    <button type="button" className="quiet bordered" disabled={!result.next} onClick={() => change(page + 1)}>Next</button>
  </nav>
}

function ReviewNotice({ api, initial, close, updated }: {
  api: Api; initial: Preview; close: () => void; updated: () => void
}) {
  const [notice, setNotice] = useState(initial)
  const [reviewed, setReviewed] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState(false)

  async function open() {
    const popup = window.open('about:blank', '_blank')
    if (!popup) { setError('Allow pop-ups to open WhatsApp.'); return }
    popup.opener = null
    setBusy(true); setError('')
    try {
      const { url, ...result } = await api.open(notice.id, reviewed)
      popup.location.replace(url)
      setNotice(previous => ({ ...previous, ...result }))
      updated()
    } catch (err) { popup.close(); setError(message(err)) } finally { setBusy(false) }
  }

  async function sent() {
    if (!window.confirm('Confirm you manually sent the reviewed message in WhatsApp.')) return
    setBusy(true); setError('')
    try {
      const result = await api.sent(notice.id)
      setNotice(previous => ({ ...previous, ...result }))
      updated()
    } catch (err) { setError(message(err)) } finally { setBusy(false) }
  }

  return <section className="panel" aria-label="Notification review">
    <div className="panel-header"><h2>Message preview</h2><button type="button" className="quiet bordered" onClick={close}>Close preview</button></div>
    <dl className="details">
      <div><dt>Student</dt><dd>{notice.student_name}</dd></div>
      <div><dt>Recipient</dt><dd>{notice.guardian_name} · {notice.phone}</dd></div>
      <div><dt>Status</dt><dd role="status">{stateLabels[notice.status]}</dd></div>
    </dl>
    {notice.duplicate && <p className="feedback">A reminder for this record and recipient already exists. Review its history before sending another.</p>}
    <p className="notification-message">{notice.message}</p>
    <label className="checkbox"><input type="checkbox" checked={reviewed} disabled={busy} onChange={e => setReviewed(e.target.checked)} />
      I reviewed the recipient and message and have permission to contact this guardian.</label>
    <div className="filter-actions">
      <button type="button" className="quiet bordered" disabled={!reviewed || busy} onClick={() => {
        void navigator.clipboard.writeText(notice.message).then(() => setCopied(true)).catch(() => setError('Could not copy the message.'))
      }}>Copy message</button>
      <button type="button" className="primary" disabled={!reviewed || busy || notice.status === 'sent' || notice.status === 'delivered'}
        onClick={() => void open()}>Open WhatsApp</button>
      {notice.status === 'opened' && <button type="button" className="quiet bordered" disabled={!reviewed || busy}
        onClick={() => void sent()}>Report manually sent</button>}
    </div>
    {copied && <p role="status">Message copied.</p>}
    {error && <p role="alert" className="feedback error">{error}</p>}
  </section>
}

function Prepare({ api, setup, inspect, updated }: { api: Api; setup: Setup; inspect: (notice: Preview) => void; updated: () => void }) {
  const [kind, setKind] = useState(setup.kinds[0].id)
  const [filters, setFilters] = useState({ kind: setup.kinds[0].id })
  const [page, setPage] = useState(1)
  const [result, setResult] = useState<Page<Candidate>>()
  const [selected, setSelected] = useState<string[]>([])
  const [choices, setChoices] = useState<Record<string, Guardian[]>>({})
  const [guardians, setGuardians] = useState<Record<string, number>>({})
  const [prepared, setPrepared] = useState<Preview[]>([])
  const [skipped, setSkipped] = useState<{ source: string; reason: string }[]>([])
  const [template, setTemplate] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const current = setup.kinds.find(item => item.id === kind)!
  const templates = setup.templates.filter(item => item.category === current.category && item.active)

  useEffect(() => {
    let active = true
    setResult(undefined); setError(''); setSelected([]); setChoices({}); setGuardians({})
    api.candidates(filters, page).then(data => { if (active) setResult(data) })
      .catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, filters, page])

  async function prepare(source?: string) {
    const sources = source ? [source] : selected
    setBusy(true); setError(''); setSkipped([])
    try {
      const data = await api.prepare({ ...filters, template, items: sources.map(id => ({
        source: id, ...(guardians[id] ? { guardian: guardians[id] } : {}),
      })) })
      setPrepared(data.prepared); setSkipped(data.skipped)
      if (source && data.prepared[0]) inspect(data.prepared[0])
      updated()
    } catch (err) { setError(message(err)) } finally { setBusy(false) }
  }

  return <section className="panel"><h2>Prepare reminders</h2>
    <form className="student-filters" onSubmit={event => {
      event.preventDefault(); setPage(1); setFilters({ ...formFilters(event.currentTarget), kind })
    }}>
      <div className="field-grid">
        <label>Reminder type<select name="kind" value={kind} disabled={busy} onChange={e => {
          setKind(e.target.value); setTemplate(''); setPage(1); setFilters({ kind: e.target.value }); setPrepared([]); setSkipped([])
        }}>{setup.kinds.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
        <label>Find students<input name="q" maxLength={160} placeholder="Name or student ID" /></label>
        <AcademicSelect label="Reminder batch" name="batch" options={setup.batches} />
        <AcademicSelect label="Reminder standard" name="standard" options={setup.standards.map(id => ({ id, name: id }))} />
        {current.category === 'fee' && <label>Billing month<input name="period" type="month" /></label>}
        {['payment', 'attendance'].includes(current.category) && <>
          <label>From date<input name="date_from" type="date" /></label><label>Through date<input name="date_to" type="date" /></label></>}
        <label>Message template<select value={template} disabled={busy} onChange={e => setTemplate(e.target.value)}>
          <option value="">Choose template</option>{templates.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      </div>
      <div className="filter-actions"><button className="quiet bordered" disabled={busy}>Apply reminder filters</button>
        <button type="button" className="primary" disabled={busy || !template || !selected.length} onClick={() => void prepare()}>Prepare selected</button></div>
    </form>
    {error && <p className="feedback error" role="alert">{error}</p>}
    {!result && !error && <p role="status">Loading eligible students…</p>}
    {result && <>
      {!result.count && <p>No eligible students match these filters.</p>}
      {!!result.count && <label className="checkbox"><input type="checkbox"
        checked={result.results.every(row => selected.includes(row.source))}
        onChange={e => setSelected(e.target.checked ? result.results.map(row => row.source) : [])} />Select this page</label>}
      <ul className="catalog-list notification-list">{result.results.map(row => <li key={row.source}>
        <label className="checkbox"><input type="checkbox" checked={selected.includes(row.source)}
          onChange={e => setSelected(previous => e.target.checked ? [...previous, row.source] : previous.filter(id => id !== row.source))} />
          <span>{row.name}<small>{row.code} · {row.standard}{row.date && ' · ' + row.date}{row.amount && ' · ' + rupees(row.amount)}</small></span></label>
        <div className="filter-actions">
          {choices[row.source] ? <select aria-label={'Guardian for ' + row.name} value={guardians[row.source] ?? ''}
            onChange={e => setGuardians(previous => ({ ...previous, [row.source]: Number(e.target.value) }))}>
            <option value="">Primary guardian</option>
            {choices[row.source].map(item => <option key={item.id} value={item.id} disabled={!item.phone}>{item.name} · {item.phone ?? 'Invalid mobile'}</option>)}
          </select> : <button type="button" className="quiet bordered" disabled={busy} onClick={() => {
            void api.guardians(row.student, kind).then(data => setChoices(previous => ({ ...previous, [row.source]: data })))
              .catch(err => setError(message(err)))
          }}>Choose guardian</button>}
          <button type="button" className="quiet bordered" disabled={busy || !template} onClick={() => void prepare(row.source)}>Prepare and review</button>
        </div>
      </li>)}</ul>
      <Paging result={result} page={page} change={setPage} />
    </>}
    {!!prepared.length && <><h3>Prepared messages</h3><ul className="catalog-list">
      {prepared.map(item => <li key={item.id}><span>{item.student_name}{item.duplicate && ' · Duplicate warning'}</span>
        <button type="button" className="quiet bordered" onClick={() => inspect(item)}>Review message</button></li>)}</ul></>}
    {skipped.map(item => <p key={item.source} className="feedback error" role="status">
      {result?.results.find(row => row.source === item.source)?.name ?? 'Skipped reminder'} · {item.reason}</p>)}
  </section>
}

function History({ api, setup, inspect, version }: { api: Api; setup: Setup; inspect: (notice: Preview) => void; version: number }) {
  const [filters, setFilters] = useState<Record<string, FormDataEntryValue>>({})
  const [page, setPage] = useState(1)
  const [result, setResult] = useState<Page<Notice>>()
  const [error, setError] = useState('')
  const [student, setStudent] = useState<{ id: string; name: string }>()
  useEffect(() => {
    let active = true
    setError('')
    api.history({ ...filters, ...(student ? { student: student.id } : {}) }, page)
      .then(data => { if (active) setResult(data) }).catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, filters, page, student, version])
  return <section className="panel"><h2>Notification history</h2>
    <form className="student-filters" onSubmit={event => { event.preventDefault(); setPage(1); setFilters(formFilters(event.currentTarget)) }}>
      <div className="field-grid">
        <label>Search history<input name="q" maxLength={160} placeholder="Student or guardian name" /></label>
        <label>Prepared from<input name="date_from" type="date" /></label><label>Prepared through<input name="date_to" type="date" /></label>
        <AcademicSelect label="History type" name="kind" options={setup.kinds} />
        <AcademicSelect label="Notification status" name="status" options={Object.entries(stateLabels).map(([id, name]) => ({ id, name }))} />
      </div><button className="quiet bordered">Apply history filters</button>
    </form>
    {student && <button type="button" className="quiet bordered" onClick={() => { setStudent(undefined); setPage(1) }}>Clear student filter · {student.name}</button>}
    {error && <p className="feedback error" role="alert">{error}</p>}
    {!result && !error && <p role="status">Loading notification history…</p>}
    {result && <>
      {!result.count && <p>No notifications match these filters.</p>}
      <ul className="catalog-list notification-list">{result.results.map(item => <li key={item.id}>
        <span><button type="button" className="student-name" onClick={() => {
          setStudent({ id: item.student, name: item.student_name }); setPage(1)
        }}>{item.student_name}</button>
          <small>{item.guardian_name} · {item.template} · {new Date(item.prepared_at).toLocaleString()}</small>
          <small>{stateLabels[item.status]}{item.initiated_by && ' · Opened by ' + item.initiated_by}</small></span>
        <button type="button" className="quiet bordered" onClick={() => void api.detail(item.id).then(inspect)
          .catch(err => setError(message(err)))}>View message</button>
      </li>)}</ul><Paging result={result} page={page} change={setPage} />
    </>}
  </section>
}

function Templates({ api, setup, updated }: { api: Api; setup: Setup; updated: () => void }) {
  const [editing, setEditing] = useState<Template | 'new'>()
  const [category, setCategory] = useState('fee')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const current = typeof editing === 'object' ? editing : undefined
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true); setError('')
    try {
      const fields = new FormData(event.currentTarget)
      await api.template({ ...Object.fromEntries(fields), category, active: fields.has('active') }, current?.id)
      updated(); setEditing(undefined)
    } catch (err) { setError(message(err)) } finally { setBusy(false) }
  }
  return <section className="panel"><div className="panel-header"><h2>Message templates</h2>
    <button type="button" className="primary" onClick={() => { setEditing('new'); setCategory('fee') }} disabled={busy}>Add template</button></div>
    {error && <p role="alert" className="feedback error">{error}</p>}
    {editing && <form className="student-form" key={current?.id ?? 0} onSubmit={save}>
      <fieldset disabled={busy}><legend>{current ? 'Edit template' : 'New template'}</legend>
        <div className="field-grid">
          <label>Template name<input name="name" required maxLength={100} defaultValue={current?.name} /></label>
          <label>Template category<select value={category} disabled={!!current} onChange={e => setCategory(e.target.value)}>
            {categories.map(item => <option key={item}>{item}</option>)}</select></label>
          <AcademicSelect label="Template language" name="language" required value={current?.language ?? 'en'}
            options={[{ id: 'en', name: 'English' }, { id: 'ta', name: 'Tamil' }]} />
        </div>
        <label>Message body<textarea name="body" rows={5} required maxLength={1500} defaultValue={current?.body} /></label>
        <p className="notification-message">{setup.variables[category]?.map(value => '{' + value + '}').join('  ')}</p>
        <label className="checkbox"><input type="checkbox" name="active" defaultChecked={current?.active ?? true} />Template active</label>
        <div className="filter-actions"><button className="primary">Save template</button>
          <button type="button" className="quiet bordered" onClick={() => setEditing(undefined)}>Cancel</button></div>
      </fieldset>
    </form>}
    <ul className="catalog-list">{setup.templates.map(item => <li key={item.id}><span>{item.name}
      <small>{item.category} · {item.language === 'ta' ? 'Tamil' : 'English'} · {item.active ? 'Active' : 'Inactive'}</small></span>
      <button type="button" className="quiet bordered" disabled={busy} onClick={() => {
        setEditing(item); setCategory(item.category); setError('')
      }}>Edit template</button></li>)}</ul>
  </section>
}

export function NotificationWorkspace({ centre, manager }: { centre: string; manager: boolean }) {
  const api = useMemo(() => notificationApi(centre), [centre])
  const [setup, setSetup] = useState<Setup>()
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)
  const [tab, setTab] = useState('prepare')
  const [preview, setPreview] = useState<Preview>()
  useEffect(() => {
    let active = true
    api.setup().then(data => { if (active) { setSetup(data); setError('') } })
      .catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, version])
  const updated = () => setVersion(value => value + 1)
  return <div className="students-workspace">
    <div className="student-toolbar">
      {['prepare', 'history', ...(manager ? ['templates'] : [])].map(item =>
        <button type="button" className={'quiet bordered' + (item === tab ? ' selected' : '')} key={item}
          onClick={() => { setTab(item); setPreview(undefined) }}>{item === 'prepare' ? 'Prepare reminders' : item === 'history' ? 'History' : 'Templates'}</button>)}
    </div>
    {error && <p role="alert" className="feedback error">{error}</p>}
    {!setup && !error && <p role="status">Loading notification settings…</p>}
    {setup && <section className="panel"><h2>Notification dashboard</h2><dl className="details">
      {Object.entries(stateLabels).map(([key, label]) => <div key={key}><dt>{label}</dt><dd>{setup.totals[key as keyof typeof setup.totals]}</dd></div>)}
    </dl></section>}
    {setup && <div hidden={!!preview} className="students-workspace">
      {tab === 'prepare' && <Prepare api={api} setup={setup} inspect={setPreview} updated={updated} />}
      {tab === 'history' && <History api={api} setup={setup} inspect={setPreview} version={version} />}
      {tab === 'templates' && manager && <Templates api={api} setup={setup} updated={updated} />}
    </div>}
    {preview && <ReviewNotice key={preview.id} api={api} initial={preview} updated={updated} close={() => setPreview(undefined)} />}
  </div>
}
