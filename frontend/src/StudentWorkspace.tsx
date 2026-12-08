import { useEffect, useMemo, useState } from 'react'
import type { FormEvent } from 'react'
import type { Workspace } from './api'
import type { BillingStudent } from './billingApi'
import { AcademicSetup, batchSchedule } from './AcademicSetup'
import { canEditCentre } from './roles'
import { AcademicSelect, StudentForm } from './StudentForm'
import { downloadFile, statuses, studentApi, studentQuery } from './studentApi'
import type { Catalog, StudentDraft, StudentPage, StudentProfile } from './studentApi'

type Screen = 'list' | 'profile' | 'admission' | 'edit' | 'setup'
type StudentApi = ReturnType<typeof studentApi>
const reason = (error: unknown) => error instanceof Error ? error.message : 'The request failed.'

function StudentPhoto({ profile, api, manager, busy, run }: {
  profile: StudentProfile; api: StudentApi; manager: boolean; busy: boolean
  run: (action: () => Promise<void>, success: string) => Promise<boolean>
}) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    let active = true
    let objectUrl = ''
    setUrl('')
    setError('')
    if (profile.has_photo) {
      api.photo(profile.id).then(blob => {
        if (active) {
          objectUrl = URL.createObjectURL(blob)
          setUrl(objectUrl)
        }
      }).catch(err => { if (active) setError(reason(err)) })
    }
    return () => {
      active = false
      if (objectUrl) URL.revokeObjectURL(objectUrl)
    }
  }, [api, profile.id, profile.has_photo, revision])

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const file = new FormData(form).get('photo')
    if (file instanceof File && file.size) {
      if (await run(async () => { await api.upload(profile.id, file) }, 'Photo saved.')) {
        form.reset()
        setRevision(value => value + 1)
      }
    }
  }

  if (profile.has_photo === undefined) return null
  return <section className="photo-block" aria-label="Student photograph">
    {url ? <img src={url} alt={'Photograph of ' + profile.full_name} /> :
      <p>{profile.has_photo ? 'Loading photo…' : 'No photograph uploaded.'}</p>}
    {error && <p className="feedback error" role="alert">{error}</p>}
    {manager && !profile.archived_at && <form onSubmit={upload}>
      <label>Photo file<input name="photo" type="file" accept="image/jpeg,image/png" required disabled={busy} /></label>
      <button className="quiet bordered" disabled={busy}>Upload photo</button>
    </form>}
    {manager && profile.has_photo && <button className="quiet bordered" disabled={busy}
      type="button" onClick={() => {
        if (window.confirm('Remove this student photograph?')) {
          void run(() => api.removePhoto(profile.id), 'Photo removed.')
        }
      }}>Remove photo</button>}
  </section>
}

export function StudentWorkspace({ centre, onBilling, onAttendance }: { centre: Workspace; onBilling?: (student: BillingStudent) => void; onAttendance?: (student: { id: string; name: string }) => void }) {
  const api = useMemo(() => studentApi(centre.id), [centre.id])
  const manager = canEditCentre(centre.role)
  const [screen, setScreen] = useState<Screen>('list')
  const [catalog, setCatalog] = useState<Catalog>()
  const [page, setPage] = useState<StudentPage>()
  const [pageNumber, setPageNumber] = useState(1)
  const [query, setQuery] = useState('')
  const [archived, setArchived] = useState(false)
  const [profile, setProfile] = useState<StudentProfile>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let active = true
    api.catalog().then(result => { if (active) setCatalog(result) })
      .catch(err => { if (active) setError(reason(err)) })
    return () => { active = false }
  }, [api])

  useEffect(() => {
    if (screen !== 'list') return
    let active = true
    setPage(undefined)
    api.list(query, pageNumber).then(result => { if (active) setPage(result) })
      .catch(err => { if (active) setError(reason(err)) })
    return () => { active = false }
  }, [api, screen, query, pageNumber])

  async function perform(action: () => Promise<void>, success = '') {
    setBusy(true)
    setNotice('')
    setError('')
    try {
      await action()
      setNotice(success)
      return true
    } catch (err) {
      setError(reason(err))
      return false
    } finally {
      setBusy(false)
    }
  }

  function show(next: Screen) {
    setError('')
    setNotice('')
    setScreen(next)
  }

  function applyFilters(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const archivedOnly = data.has('archived')
    data.delete('archived')
    setArchived(archivedOnly)
    setQuery(studentQuery(data, archivedOnly))
    setPageNumber(1)
    setError('')
  }

  function save(draft: StudentDraft) {
    const id = screen === 'edit' ? profile?.id : undefined
    void perform(async () => {
      setProfile(await api.save(draft, id))
      setScreen('profile')
    }, id ? 'Student profile updated.' : 'Student admitted.')
  }

  const profileBatch = catalog?.batches.find(batch => batch.id === profile?.batch || batch.name === profile?.batch_name)
  const detail = profile ? [
    ['Student ID', profile.code], ['Status', profile.archived_at ? 'Archived' : profile.status],
    ['School', profile.school_name], ['Standard', profile.standard], ['Board', profile.board_name],
    ['Medium', profile.medium_name], ['Batch', profile.batch_name], ['Tuition timings', profileBatch && batchSchedule(profileBatch)],
    ['Admission date', profile.admission_date], ['Date of birth', profile.date_of_birth], ['Gender', profile.gender],
    ['Residential address', profile.address], ['Remarks', profile.remarks], ['Primary phone', profile.primary_phone],
  ] : []
  const currentFilters = new URLSearchParams(query)

  return <div className="students-workspace">
    <div className="student-toolbar">
      <button type="button" className={'quiet bordered' + (screen === 'list' ? ' selected' : '')}
        disabled={busy} onClick={() => show('list')}>Student directory</button>
      {manager && <>
        <button type="button" className="quiet bordered" disabled={busy} onClick={() => show('setup')}>Academic setup</button>
        <button type="button" className="primary" disabled={busy} onClick={() => show('admission')}>Admit student</button>
      </>}
    </div>
    {error && <p className="feedback error" role="alert">{error}</p>}
    {notice && <p className="feedback success" role="status">{notice}</p>}
    {!catalog && !error && <p role="status">Loading academic options…</p>}
    {catalog && screen === 'setup' && manager && <AcademicSetup catalog={catalog} busy={busy}
      save={(type, data, id) => perform(async () => {
        await api.saveCatalog(type, data, id)
        setCatalog(await api.catalog())
      }, id ? 'Academic item updated.' : 'Academic item created.')} />}
    {catalog && (screen === 'admission' || screen === 'edit') && manager && <section className="panel">
      <h2>{screen === 'admission' ? 'Student admission' : 'Edit student profile'}</h2>
      <StudentForm catalog={catalog} profile={screen === 'edit' ? profile : undefined} busy={busy}
        save={save} cancel={() => show(screen === 'edit' ? 'profile' : 'list')} />
    </section>}
    {screen === 'profile' && profile && <section className="panel">
      <div className="panel-header"><h2>{profile.full_name}</h2>
        {onAttendance && <button type="button" className="quiet bordered" disabled={busy}
          onClick={() => onAttendance({ id: profile.id, name: profile.full_name })}>Attendance history</button>}
        {onBilling && <button type="button" className="quiet bordered" disabled={busy}
          onClick={() => onBilling(profile)}>Fee and payment history</button>}
        {manager && !profile.archived_at && <div className="flex flex-wrap gap-2">
          <button className="quiet bordered" type="button" disabled={busy} onClick={() => show('edit')}>Edit profile</button>
          <button className="quiet bordered" type="button" disabled={busy} onClick={() => {
            if (window.confirm('Archive this student and remove them from the current directory?')) {
              void perform(async () => {
                await api.archive(profile.id)
                setProfile(await api.profile(profile.id))
              }, 'Student archived.')
            }
          }}>Archive student</button>
        </div>}
      </div>
      <dl className="details student-details">
        {detail.filter(([, value]) => value !== undefined && value !== '').map(([key, value]) =>
          <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}
      </dl>
      {profile.guardians?.length ? <section className="student-guardians">
        <h3>Guardians</h3>
        <ul className="catalog-list">
          {profile.guardians.map((guardian, index) => <li key={index}>
            <span>{guardian.name} <small>{guardian.relationship}{index === 0 ? ' · Primary' : ''}</small></span>
            <span>{guardian.phone}{guardian.alternative_phone && <small>{guardian.alternative_phone}</small>}</span>
          </li>)}
        </ul>
      </section> : null}
      <StudentPhoto api={api} profile={profile} manager={manager} busy={busy} run={(action, success) =>
        perform(async () => { await action(); setProfile(await api.profile(profile.id)) }, success)} />
    </section>}
    {screen === 'list' && catalog && <section className="panel">
      <div className="panel-header"><h2>Student directory</h2>
        {manager && <div className="flex flex-wrap gap-2">
          {(['csv', 'xlsx'] as const).map(extension => <button key={extension} className="quiet bordered"
            type="button" disabled={busy} onClick={() => void perform(async () => {
              downloadFile(await api.export(extension, query), 'students.' + extension)
            })}>{extension === 'csv' ? 'Export CSV' : 'Export Excel'}</button>)}
        </div>}
      </div>
      <form className="student-filters" onSubmit={applyFilters}>
        <div className="field-grid">
          <label>Search students<input name="q" maxLength={160} defaultValue={currentFilters.get('q') ?? ''}
            placeholder={centre.role === 'teacher' ? 'Name or student ID' : 'Name, student ID or phone'} /></label>
          <AcademicSelect label="Standard filter" name="standard" value={currentFilters.get('standard') ?? ''}
            options={catalog.standards.map(id => ({ id, name: id }))} />
          <AcademicSelect label="Board filter" name="board" value={currentFilters.get('board') ?? ''}
            options={catalog.options.filter(option => option.kind === 'board')} />
          <AcademicSelect label="Medium filter" name="medium" value={currentFilters.get('medium') ?? ''}
            options={catalog.options.filter(option => option.kind === 'medium')} />
          <AcademicSelect label="Batch filter" name="batch" value={currentFilters.get('batch') ?? ''} options={catalog.batches} />
          <AcademicSelect label="Status filter" name="status" value={currentFilters.get('status') ?? ''}
            options={statuses.map(id => ({ id, name: id }))} />
        </div>
        <div className="filter-actions">
          {manager && <label className="checkbox"><input name="archived" type="checkbox" defaultChecked={archived} />Archived only</label>}
          <button className="quiet bordered" disabled={busy}>Apply filters</button>
        </div>
      </form>
      {!page && !error && <p role="status">Loading students…</p>}
      {page && (page.count === 0 ? <p>No students match these filters.</p> : <>
        <ul className="roster-list" aria-label="Student results">
          {page.results.map(student => <li key={student.id}>
            <button type="button" className="student-name" disabled={busy} onClick={() => void perform(async () => {
              setProfile(await api.profile(student.id))
              setScreen('profile')
            })}>{student.full_name}<small>{student.code}</small></button>
            <span>{student.standard} · {student.board_name}<small>{student.batch_name}</small></span>
            <span className="status-label">{student.archived_at ? 'Archived' : student.status}</span>
          </li>)}
        </ul>
        <nav className="pagination" aria-label="Student pages">
          <button className="quiet bordered" type="button" disabled={!page.previous || busy}
            onClick={() => setPageNumber(value => value - 1)}>Previous</button>
          <p>Page {pageNumber} · {page.count} students</p>
          <button className="quiet bordered" type="button" disabled={!page.next || busy}
            onClick={() => setPageNumber(value => value + 1)}>Next</button>
        </nav>
      </>)}
    </section>}
  </div>
}
