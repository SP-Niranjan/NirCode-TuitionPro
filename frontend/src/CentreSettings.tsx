import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { request } from './api'
import { paymentMethods } from './billingApi'
import { AcademicSelect } from './StudentForm'
import { CentreLogo } from './CentreLogo'

type Profile = { address: string; contact_phone: string; academic_year: string; payment_methods: string[] }
type Staff = { results: { id: number; username: string; role: string }[]; next: string | null; previous: string | null }

export function CentreSettings({ centre, logoChanged }: { centre: string; logoChanged: (hasLogo: boolean) => void }) {
  const base = 'centres/' + centre + '/'
  const [profile, setProfile] = useState<Profile>()
  const [staff, setStaff] = useState<Staff>()
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const refresh = () => setRevision(value => value + 1)

  useEffect(() => {
    let active = true
    request<Profile>(base + 'settings/').then(data => { if (active) setProfile(data) })
      .catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [base])
  useEffect(() => {
    let active = true
    request<Staff>(base + 'staff/?page=' + page).then(data => { if (active) setStaff(data) })
      .catch(err => { if (active) setError(err.message) })
    return () => { active = false }
  }, [base, page, revision])

  async function perform(action: () => Promise<void>, label: string) {
    setBusy(true); setError(''); setNotice('')
    try { await action(); setNotice(label) }
    catch (err) { setError(err instanceof Error ? err.message : 'Settings could not be saved.') }
    finally { setBusy(false) }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    void perform(async () => setProfile(await request<Profile>(base + 'settings/', {
      method: 'PATCH', body: JSON.stringify({ ...Object.fromEntries(form), payment_methods: form.getAll('payment_methods') }),
    })), 'Centre settings saved.')
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = Object.fromEntries(new FormData(form))
    void perform(async () => {
      await request(base + 'staff/', { method: 'POST', body: JSON.stringify(data) })
      form.reset()
      refresh()
    }, 'Staff account created.')
  }

  return <div className="students-workspace">
    {error && <p role="alert" className="feedback error">{error}</p>}
    {notice && <p role="status" className="feedback success">{notice}</p>}
    <section className="panel"><h2>Centre settings</h2>
      {profile ? <form onSubmit={save} className="student-form">
        <fieldset disabled={busy}><legend>Centre contact and billing defaults</legend>
          <label>Centre address<textarea name="address" rows={2} maxLength={500} defaultValue={profile.address} /></label>
          <div className="field-grid">
            <label>Centre phone<input name="contact_phone" type="tel" maxLength={24} defaultValue={profile.contact_phone} /></label>
            <label>Default academic year<input name="academic_year" maxLength={9} placeholder="2026-2027" defaultValue={profile.academic_year} /></label>
          </div>
          <fieldset className="weekday-fields"><legend>Enabled payment methods</legend>
            {Object.entries(paymentMethods).map(([key, label]) => <label key={key}>
              <input type="checkbox" name="payment_methods" value={key} defaultChecked={profile.payment_methods.includes(key)} />{label}
            </label>)}
          </fieldset>
          <button className="primary">Save centre settings</button>
        </fieldset>
      </form> : !error && <p role="status">Loading centre settings…</p>}
    </section>
    <CentreLogo centre={centre} manage changed={logoChanged} />
    <section className="panel"><h2>Staff accounts</h2>
      <form onSubmit={add} className="student-form">
        <fieldset disabled={busy}><legend>Create a teacher or accountant</legend>
          <div className="field-grid">
            <label>Staff username<input name="username" required maxLength={150} autoComplete="off" /></label>
            <label>Initial password<input name="password" required type="password" maxLength={1024} autoComplete="new-password" /></label>
            <AcademicSelect label="Staff role" name="role" required value="teacher"
              options={[{ id: 'teacher', name: 'Teacher' }, { id: 'accountant', name: 'Accountant' }]} />
          </div><button className="primary">Create staff account</button>
        </fieldset>
      </form>
      {!staff && !error && <p role="status">Loading staff accounts…</p>}
      {staff && <>
        {!staff.results.length && <p>No staff accounts on this page.</p>}
        <ul className="catalog-list">{staff.results.map(member => <li key={member.id}><span>{member.username}<small>{member.role}</small></span>
          <button type="button" className="quiet bordered" disabled={busy} onClick={() => {
            if (window.confirm('Remove this staff member’s access to this centre?')) {
              void perform(async () => { await request(base + 'staff/' + member.id + '/', { method: 'DELETE' }); setPage(1); refresh() },
                'Centre access removed.')
            }
          }}>Revoke centre access</button></li>)}</ul>
        <nav className="pagination" aria-label="Staff pages">
          <button type="button" className="quiet bordered" disabled={!staff.previous || busy} onClick={() => setPage(page - 1)}>Previous staff</button>
          <button type="button" className="quiet bordered" disabled={!staff.next || busy} onClick={() => setPage(page + 1)}>Next staff</button>
        </nav>
      </>}
    </section>
  </div>
}
