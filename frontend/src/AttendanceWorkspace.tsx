import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import { AcademicSelect } from './StudentForm'
import { downloadFile } from './studentApi'
import { attendanceApi, percentageLabel, statusLabel, statuses } from './attendanceApi'
import type { Api, Day, Mark, Report, Setup, Status, Summary } from './attendanceApi'

const message = (error: unknown) => error instanceof Error ? error.message : 'Attendance request failed.'
const options = statuses.map(id => ({ id, name: statusLabel(id) }))

function Totals({ summary }: { summary: Summary }) {
  return <dl className="details attendance-totals">
    {statuses.map(status => <div key={status}><dt>{statusLabel(status)}</dt><dd>{summary[status]}</dd></div>)}
    <div><dt>Attendance</dt><dd>{percentageLabel(summary.percentage)}</dd></div>
  </dl>
}

export function AttendanceToday({ centre }: { centre: string }) {
  const [summary, setSummary] = useState<Summary>()
  const [error, setError] = useState(false)
  useEffect(() => {
    let active = true
    attendanceApi(centre).today().then(result => { if (active) setSummary(result) })
      .catch(() => { if (active) setError(true) })
    return () => { active = false }
  }, [centre])
  return <section className="panel"><h2>Today's attendance</h2>
    {summary ? <Totals summary={summary} /> : <p role="status">{error ? 'Attendance could not be loaded.' : 'Loading attendance…'}</p>}
  </section>
}

function CorrectionForm({ api, mark, refresh, close }: {
  api: Api; mark: Mark; refresh: () => Promise<void>; close: () => void
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [history, setHistory] = useState<Awaited<ReturnType<Api['corrections']>>>()
  useEffect(() => {
    let active = true
    api.corrections(mark.id).then(rows => { if (active) setHistory(rows) })
      .catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, mark.id])
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await api.correct(mark.id, { ...Object.fromEntries(new FormData(event.currentTarget)), version: mark.version })
      await refresh()
      close()
    } catch (err) { setError(message(err)) } finally { setBusy(false) }
  }
  return <form className="student-form" onSubmit={submit}>
    <fieldset disabled={busy}><legend>Correct attendance</legend>
      {error && <p className="feedback error" role="alert">{error}</p>}
      <div className="field-grid">
        <AcademicSelect label="Corrected status" name="status" required options={options} value={mark.status} />
        <label>Corrected remarks<input name="remarks" maxLength={500} defaultValue={mark.remarks} /></label>
        <label>Correction reason<input name="reason" maxLength={240} required /></label>
      </div>
      <div className="filter-actions"><button className="primary">Save correction</button>
        <button type="button" className="quiet bordered" onClick={close}>Cancel</button></div>
      {history?.map((item, index) => <p key={index}>{statusLabel(item.before.status)} → {statusLabel(item.after.status)} · {item.reason}</p>)}
    </fieldset>
  </form>
}

type Draft = { status: Status | ''; remarks: string }
const empty: Draft = { status: '', remarks: '' }

function Daily({ api, setup }: { api: Api; setup: Setup }) {
  const [batch, setBatch] = useState('')
  const [date, setDate] = useState(setup.today)
  const [standard, setStandard] = useState('')
  const [day, setDay] = useState<Day>()
  const [session, setSession] = useState<number>()
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [drafts, setDrafts] = useState<Record<string, Draft>>({})
  const [correction, setCorrection] = useState<Mark>()
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const filter = useMemo(() => ({ batch, date, ...(standard ? { standard } : {}) }), [batch, date, standard])
  useEffect(() => {
    let active = true
    setDay(undefined); setSession(undefined); setDrafts({}); setCorrection(undefined); setNotice(''); setError('')
    if (batch && date) api.day(filter).then(result => {
      if (active) { setDay(result); setSession(result.sessions[0]?.id) }
    }).catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, batch, date, filter])

  const selectedBatch = setup.batches.find(item => String(item.id) === batch)
  const marks = day?.marks.filter(item => item.session === session) ?? []
  const roster = day?.roster ?? []
  const historical = marks.filter(item => !roster.some(student => student.student === item.student))

  async function save(all = false, individual?: string) {
    const rows = Object.entries(drafts).filter(([id, value]) => value.status && (!individual || id === individual))
      .map(([student, value]) => ({ student, ...value }))
    setBusy(true); setError(''); setNotice('')
    try {
      const result = await api.mark({ ...filter, ...(session ? { session } : { start_time: start, end_time: end }),
        ...(all ? { all_present: true } : { marks: rows }) })
      setSession(result.session.id)
      setDay(await api.day(filter))
      setDrafts(previous => individual
        ? Object.fromEntries(Object.entries(previous).filter(([id]) => id !== individual)) : {})
      setNotice(result.created ? 'Attendance saved.' : 'Attendance was already recorded.')
    } catch (err) { setError(message(err)) } finally { setBusy(false) }
  }

  function setDraft(id: string, values: Partial<Draft>) {
    setDrafts(previous => ({ ...previous, [id]: { ...(previous[id] ?? empty), ...values } }))
  }

  return <section className="panel"><h2>Daily attendance</h2>
    <div className="field-grid">
      <label>Attendance batch<select value={batch} disabled={busy} onChange={e => {
        const item = setup.batches.find(row => String(row.id) === e.target.value)
        setBatch(e.target.value); setStart(item?.start_time ?? ''); setEnd(item?.end_time ?? '')
      }}><option value="">Choose batch</option>{setup.batches.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label>
      <label>Attendance date<input type="date" value={date} max={setup.today} disabled={busy} onChange={e => setDate(e.target.value)} /></label>
      <label>Attendance standard<select value={standard} disabled={busy} onChange={e => setStandard(e.target.value)}>
        <option value="">All standards</option>{setup.standards.map(value => <option key={value}>{value}</option>)}</select></label>
    </div>
    {notice && <p role="status" className="feedback success">{notice}</p>}
    {error && <p role="alert" className="feedback error">{error}</p>}
    {batch && date && !day && !error && <p role="status">Loading roster…</p>}
    {day && <>
      <div className="field-grid">
        <label>Attendance session<select value={session ?? ''} disabled={busy} onChange={e => {
          setSession(e.target.value ? Number(e.target.value) : undefined); setDrafts({}); setCorrection(undefined)
          setStart(selectedBatch?.start_time ?? ''); setEnd(selectedBatch?.end_time ?? '')
        }}>
          <option value="">New session</option>
          {day.sessions.map(item => <option value={item.id} key={item.id}>{item.start_time}–{item.end_time}</option>)}
        </select></label>
        {!session && <><label>Session starts<input type="time" value={start} disabled={busy} onChange={e => setStart(e.target.value)} /></label>
          <label>Session ends<input type="time" value={end} disabled={busy} onChange={e => setEnd(e.target.value)} /></label></>}
      </div>
      {!day.instructional && !session && <p>This date is outside the batch tuition days.</p>}
      {!roster.length && !historical.length && <p>No eligible students for this selection.</p>}
      {Boolean(roster.length || historical.length) && <ul className="catalog-list attendance-list">
        {[...roster, ...historical].map(student => {
          const id = student.student
          const mark = marks.find(row => row.student === id)
          const draft = drafts[id] ?? empty
          return <li key={id}><span>{student.full_name}<small>{student.code} · {student.standard}</small></span>
            {mark ? <div className="filter-actions"><span>{statusLabel(mark.status)}{mark.remarks && ' · ' + mark.remarks}</span>
              <button className="quiet bordered" type="button" disabled={busy} onClick={() => setCorrection(mark)}>Correct</button></div>
            : <div className="filter-actions">
              <select aria-label={'Status for ' + student.full_name} value={draft.status} disabled={busy}
                onChange={e => setDraft(id, { status: e.target.value as Draft['status'] })}>
                <option value="">Unmarked</option>{options.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
              </select>
              <input aria-label={'Remarks for ' + student.full_name} placeholder="Optional remarks" value={draft.remarks} maxLength={500}
                disabled={busy} onChange={e => setDraft(id, { remarks: e.target.value })} />
              <button className="quiet bordered" type="button" disabled={busy || !draft.status || (!session && !day.instructional)}
                onClick={() => void save(false, id)}>Save student</button>
            </div>}
          </li>
        })}
      </ul>}
      <div className="filter-actions">
        <button className="primary" type="button" disabled={busy || (!session && !day.instructional) || !Object.values(drafts).some(row => row.status)}
          onClick={() => void save()}>Save selected attendance</button>
        <button className="quiet bordered" type="button" disabled={busy || (!session && !day.instructional) || !roster.some(student => !marks.some(mark => mark.student === student.student))}
          onClick={() => { if (window.confirm('Mark all unmarked students present? Existing marks will stay as recorded.')) void save(true) }}>Mark all present</button>
      </div>
      {correction && <CorrectionForm key={correction.id} api={api} mark={correction}
        refresh={async () => { setDay(await api.day(filter)); setNotice('Attendance corrected.') }} close={() => setCorrection(undefined)} />}
    </>}
  </section>
}

function Reports({ api, setup, student }: { api: Api; setup: Setup; student?: { id: string; name: string } }) {
  const [filters, setFilters] = useState<object>({})
  const [page, setPage] = useState(1)
  const [report, setReport] = useState<Report>()
  const [correction, setCorrection] = useState<Mark>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setReport(undefined); setError('')
    api.report(filters, page, student?.id).then(data => { if (active) setReport(data) })
      .catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api, filters, page, student?.id])
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCorrection(undefined); setPage(1)
    setFilters(Object.fromEntries([...new FormData(event.currentTarget)].filter(([, value]) => Boolean(value))))
  }
  return <section className="panel">
    <div className="panel-header"><h2>{student ? student.name + ' · Attendance history' : 'Attendance reports'}</h2>
      <div className="filter-actions">{['csv', 'xlsx'].map(ext => <button className="quiet bordered" type="button" key={ext} disabled={!report}
        onClick={() => void api.export(filters, ext, student?.id).then(blob => downloadFile(blob, 'attendance.' + ext))
          .catch(err => setError(message(err)))}>{ext === 'csv' ? 'Export CSV' : 'Export Excel'}</button>)}</div>
    </div>
    <form className="student-filters" onSubmit={submit}>
      <div className="field-grid">
        <label>From date<input name="date_from" type="date" /></label><label>Through date<input name="date_to" type="date" /></label>
        {!student && <label>Search students<input name="q" maxLength={160} placeholder="Name or student ID" /></label>}
        <AcademicSelect label="Report batch" name="batch" options={setup.batches} />
        <AcademicSelect label="Report standard" name="standard" options={setup.standards.map(id => ({ id, name: id }))} />
        <AcademicSelect label="Group results by" name="group" options={[
          { id: 'day', name: 'Day' }, { id: 'month', name: 'Month' }, { id: 'batch', name: 'Batch' },
          { id: 'standard', name: 'Standard' }, { id: 'student', name: 'Student' },
        ]} />
      </div><button className="quiet bordered">Apply report filters</button>
    </form>
    {error && <p className="feedback error" role="alert">{error}</p>}
    {!report && !error && <p role="status">Loading attendance report…</p>}
    {report && <>
      <Totals summary={report.summary} />
      {!report.count && <p>No attendance records match.</p>}
      <ul className="catalog-list attendance-list">{report.results.map((row, index) => 'label' in row
        ? <li key={index}><strong>{row.label}</strong><span>{percentageLabel(row.percentage)}<small>{statuses.map(status => statusLabel(status) + ' ' + row[status]).join(' · ')}</small></span></li>
        : <li key={row.id}><span>{row.full_name}<small>{row.date} · {row.batch} · {row.start_time}–{row.end_time} · {row.standard}</small></span>
          <div className="filter-actions"><span>{statusLabel(row.status)}{row.remarks && ' · ' + row.remarks}</span>
            <button className="quiet bordered" type="button" onClick={() => setCorrection(row)}>Correct</button></div></li>)}</ul>
      <nav aria-label="Attendance report pages" className="pagination">
        <button type="button" className="quiet bordered" disabled={!report.previous} onClick={() => { setCorrection(undefined); setPage(page - 1) }}>Previous</button>
        <p>Page {page} · {report.count} results</p>
        <button type="button" className="quiet bordered" disabled={!report.next} onClick={() => { setCorrection(undefined); setPage(page + 1) }}>Next</button>
      </nav>
    </>}
    {correction && <CorrectionForm key={correction.id} api={api} mark={correction}
      refresh={async () => setReport(await api.report(filters, page, student?.id))} close={() => setCorrection(undefined)} />}
  </section>
}

export function AttendanceWorkspace({ centre, student }: { centre: string; student?: { id: string; name: string } }) {
  const api = useMemo(() => attendanceApi(centre), [centre])
  const [setup, setSetup] = useState<Setup>()
  const [error, setError] = useState('')
  const [screen, setScreen] = useState<'daily' | 'reports' | 'history'>(student ? 'history' : 'daily')
  useEffect(() => {
    let active = true
    api.setup().then(data => { if (active) setSetup(data) }).catch(err => { if (active) setError(message(err)) })
    return () => { active = false }
  }, [api])
  return <div className="students-workspace">
    <div className="student-toolbar">
      <button className="quiet bordered" type="button" onClick={() => setScreen('daily')}>Mark attendance</button>
      <button className="quiet bordered" type="button" onClick={() => setScreen('reports')}>Reports</button>
      {student && <button className="quiet bordered" type="button" onClick={() => setScreen('history')}>Student history</button>}
    </div>
    {error && <p role="alert">{error}</p>}
    {!setup && !error && <p role="status">Loading attendance settings…</p>}
    {setup && (screen === 'daily' ? <Daily api={api} setup={setup} /> :
      <Reports key={screen} api={api} setup={setup} student={screen === 'history' ? student : undefined} />)}
  </div>
}
