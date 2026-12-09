import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { account, centre, login, logout, platformAdminUrl, rename, restore } from './api'
import type { Account, Workspace } from './api'
import { canEditCentre, roles } from './roles'
import { StudentWorkspace } from './StudentWorkspace'
import { BillingWorkspace } from './BillingWorkspace'
import { AttendanceToday, AttendanceWorkspace } from './AttendanceWorkspace'
import { NotificationWorkspace } from './NotificationWorkspace'
import { AnalyticsWorkspace, PlatformOverview } from './AnalyticsWorkspace'
import { PasswordDialog } from './PasswordDialog'
import { CentreSettings } from './CentreSettings'
import { CentreLogo } from './CentreLogo'
import type { BillingStudent } from './billingApi'

function Brand() {
  return <div className="brand">
    <span className="mark" aria-hidden="true">N</span>
    <span>TuitionPro<small>NIRCODE</small></span>
  </div>
}

const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong.'

export function App() {
  const [user, setUser] = useState<Account | null>(null)
  const [id, setId] = useState('')
  const [workspace, setWorkspace] = useState<Workspace>()
  const [busy, setBusy] = useState(true)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [editing, setEditing] = useState(false)
  const [menu, setMenu] = useState(false)
  const [changingPassword, setChangingPassword] = useState(false)
  const [section, setSection] = useState<'centre' | 'students' | 'billing' | 'attendance' | 'notifications' | 'dashboard' | 'reports' | 'platform' | 'settings'>('centre')
  const [attendanceStudent, setAttendanceStudent] = useState<{ id: string; name: string }>()
  const [billingStudent, setBillingStudent] = useState<BillingStudent>()
  const [dark, setDark] = useState(() => localStorage.getItem('tuitionpro-theme') === 'dark')

  function applyUser(current: Account) {
    setUser(current)
    setId(current.centres[0]?.id ?? '')
  }

  function clearSession() {
    setChangingPassword(false)
    setSection('centre')
    setBillingStudent(undefined)
    setAttendanceStudent(undefined)
    setUser(null)
    setId('')
    setEditing(false)
    setMenu(false)
    setNotice('')
  }

  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
    localStorage.setItem('tuitionpro-theme', dark ? 'dark' : 'light')
  }, [dark])

  useEffect(() => {
    restore().then(async valid => { if (valid) applyUser(await account()) })
      .catch(err => setError(errorText(err))).finally(() => setBusy(false))
    window.addEventListener('session-expired', clearSession)
    return () => window.removeEventListener('session-expired', clearSession)
  }, [])

  useEffect(() => {
    setWorkspace(undefined)
    setEditing(false)
    if (!id) return
    let active = true
    setLoading(true)
    centre(id).then(result => { if (active) setWorkspace(result) })
      .catch(err => { if (active) setError(errorText(err)) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [id])

  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      applyUser(await login(String(fields.get('username')), String(fields.get('password'))))
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  async function signOut() {
    setBusy(true)
    setError('')
    try {
      await logout()
      clearSession()
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!workspace) return
    const name = String(new FormData(event.currentTarget).get('name')).trim()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const result = await rename(workspace.id, name)
      setWorkspace(result)
      setUser(current => current && {
        ...current, centres: current.centres.map(item => item.id === result.id ? result : item),
      })
      setEditing(false)
      setNotice('Centre name updated.')
    } catch (err) {
      setError(errorText(err))
    } finally {
      setBusy(false)
    }
  }

  const theme = <button type="button" className="quiet" onClick={() => setDark(!dark)}>
    {dark ? 'Light mode' : 'Dark mode'}
  </button>
  const errorBanner = error && <p className="feedback error" role="alert">{error}</p>

  if (!user) return <div className="login-layout">
    <aside className="login-brand">
      <Brand />
      <div className="login-title"><p className="eyebrow">NIRCODE TUITIONPRO</p>
        <p className="hero">Tuition centre<br />management</p>
      </div>
    </aside>
    <main className="login-main">
      <div className="theme-slot">{theme}</div>
      <form className="login-form" onSubmit={authenticate}>
        <h1>Sign in</h1>
        {notice && <p role="status" className="feedback success">{notice}</p>}
        {errorBanner}
        <label>Username<input name="username" required autoComplete="username" /></label>
        <label>Password<input name="password" required type="password" autoComplete="current-password" /></label>
        <button className="primary w-full" disabled={busy}>{busy ? 'Please wait…' : 'Sign in'}</button>
      </form>
    </main>
  </div>

  const canAttend = workspace && (canEditCentre(workspace.role) || workspace.role === 'teacher')
  const canBill = workspace && (canEditCentre(workspace.role) || workspace.role === 'accountant')
  return <div className="workspace-layout">
    <header className="mobile-bar"><Brand />
      <button className="quiet" type="button" aria-expanded={menu} aria-controls="workspace-nav"
        onClick={() => setMenu(!menu)}>{menu ? 'Close menu' : 'Menu'}</button>
    </header>
    <aside className={'sidebar' + (menu ? ' open' : '')} id="workspace-nav">
      <div className="desktop-brand"><Brand /></div>
      <nav aria-label="Workspace">
        <a href="#workspace" className={section === 'centre' ? 'active-link' : undefined}
          aria-current={section === 'centre' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('centre') }}>Centre workspace</a>
        {id && <a href="#workspace" className={section === 'dashboard' ? 'active-link' : undefined}
          aria-current={section === 'dashboard' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('dashboard') }}>Dashboard</a>}
        {id && <a href="#workspace" className={section === 'reports' ? 'active-link' : undefined}
          aria-current={section === 'reports' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('reports') }}>Reports</a>}
        {id && <a href="#workspace" className={section === 'students' ? 'active-link' : undefined}
          aria-current={section === 'students' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('students') }}>Students</a>}
        {canBill && <a href="#workspace" className={section === 'billing' ? 'active-link' : undefined}
          aria-current={section === 'billing' ? 'page' : undefined} onClick={() => {
            setMenu(false); setBillingStudent(undefined); setSection('billing')
          }}>Fees and payments</a>}
        {canAttend && <a href="#workspace" className={section === 'attendance' ? 'active-link' : undefined}
          aria-current={section === 'attendance' ? 'page' : undefined} onClick={() => {
            setMenu(false); setAttendanceStudent(undefined); setSection('attendance')
          }}>Attendance</a>}
        {(canBill || canAttend) && <a href="#workspace" className={section === 'notifications' ? 'active-link' : undefined}
          aria-current={section === 'notifications' ? 'page' : undefined} onClick={() => {
            setMenu(false); setSection('notifications')
          }}>Notifications</a>}
        {workspace && canEditCentre(workspace.role) && <a href="#workspace" className={section === 'settings' ? 'active-link' : undefined}
          aria-current={section === 'settings' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('settings') }}>Settings</a>}
        {user.platformRole && <a href="#workspace" className={section === 'platform' ? 'active-link' : undefined}
          aria-current={section === 'platform' ? 'page' : undefined} onClick={() => { setMenu(false); setSection('platform') }}>Platform overview</a>}
        {user.platformRole && <a href={platformAdminUrl}>Platform administration</a>}
      </nav>
      <div className="sidebar-footer"><p>{user.username}</p>{theme}
        <button type="button" className="quiet" disabled={busy} onClick={() => setChangingPassword(true)}>Change password</button>
        <button type="button" className="quiet" disabled={busy} onClick={signOut}>Sign out</button>
      </div>
    </aside>
    {changingPassword && <PasswordDialog close={() => setChangingPassword(false)}
      changed={() => { clearSession(); setError(''); setNotice('Password changed. Sign in again.') }} />}
    <main className="workspace" id="workspace">
      <header className="page-header">
        <h1>{section === 'settings' ? 'Settings' : section === 'dashboard' ? 'Dashboard' : section === 'reports' ? 'Reports' : section === 'platform' ? 'Platform overview' : section === 'students' ? 'Students' : section === 'notifications' ? 'Notifications' : section === 'attendance' && canAttend ? 'Attendance' : section === 'billing' && canBill ? 'Fees and payments' : 'Centre workspace'}</h1>
        {!!user.centres.length && <label>Active centre
          <select value={id} disabled={busy} onChange={event => {
            setId(event.target.value); setBillingStudent(undefined); setAttendanceStudent(undefined); setError(''); setNotice('')
          }}>
            {user.centres.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </label>}
      </header>
      {errorBanner}
      {notice && <p className="feedback success" role="status">{notice}</p>}
      {!id && section !== 'platform' && <section className="panel"><h2>No centres available</h2>
        <p>{user.platformRole ? 'Create a centre in platform administration.' : 'Ask your administrator to assign you to a centre.'}</p>
      </section>}
      {id && loading && <p role="status">Loading centre…</p>}
      {workspace && canEditCentre(workspace.role) && section === 'settings' && <CentreSettings key={workspace.id} centre={workspace.id} logoChanged={has_logo => setWorkspace(current => current && { ...current, has_logo })} />}
      {user.platformRole && section === 'platform' && <PlatformOverview />}
      {workspace && (section === 'dashboard' || section === 'reports') &&
        <AnalyticsWorkspace key={workspace.id} centre={workspace.id} mode={section} dark={dark} actions={[
          { label: 'View reports', run: () => setSection('reports') },
          ...(canAttend ? [{ label: 'Mark attendance', run: () => { setAttendanceStudent(undefined); setSection('attendance') } }] : []),
          ...(canBill ? [{ label: 'Manage fees', run: () => { setBillingStudent(undefined); setSection('billing') } }] : []),
          { label: 'Prepare reminders', run: () => setSection('notifications') },
        ]} />}
      {workspace && section === 'students' && <StudentWorkspace key={workspace.id} centre={workspace}
        onBilling={canBill ? student => { setBillingStudent(student); setSection('billing') } : undefined}
        onAttendance={canAttend ? student => { setAttendanceStudent(student); setSection('attendance') } : undefined} />}
      {workspace && (canBill || canAttend) && section === 'notifications' &&
        <NotificationWorkspace key={workspace.id} centre={workspace.id} manager={canEditCentre(workspace.role)} />}
      {workspace && canAttend && section === 'attendance' &&
        <AttendanceWorkspace key={workspace.id + ':' + (attendanceStudent?.id ?? '')} centre={workspace.id} student={attendanceStudent} />}
      {workspace && canAttend && section === 'centre' && <AttendanceToday key={workspace.id} centre={workspace.id} />}
      {workspace && canBill && section === 'billing' &&
        <BillingWorkspace key={workspace.id + ':' + (billingStudent?.id ?? '')} centre={workspace} initialStudent={billingStudent} />}
      {workspace && (section === 'centre' || section === 'billing' && !canBill || section === 'attendance' && !canAttend || section === 'settings' && !canEditCentre(workspace.role)) && <section className="panel">
        <div className="panel-header"><h2>Centre details</h2>
          {!editing && canEditCentre(workspace.role) &&
            <button type="button" className="quiet bordered" onClick={() => setEditing(true)}>Edit name</button>}
        </div>
        {workspace.has_logo && <CentreLogo key={workspace.id} centre={workspace.id} />}
        <dl className="details">
          <div><dt>Name</dt><dd>{workspace.name}</dd></div>
          <div><dt>Centre code</dt><dd>{workspace.slug}</dd></div>
          <div><dt>Your role</dt><dd>{roles[workspace.role]}</dd></div>
        </dl>
        {editing && <form className="edit-form" onSubmit={save}>
          <label>New centre name<input name="name" required maxLength={160} defaultValue={workspace.name} /></label>
          <div className="flex flex-wrap gap-2">
            <button className="primary" disabled={busy}>Save name</button>
            <button className="quiet bordered" type="button" disabled={busy} onClick={() => setEditing(false)}>Cancel</button>
          </div>
        </form>}
      </section>}
    </main>
  </div>
}
