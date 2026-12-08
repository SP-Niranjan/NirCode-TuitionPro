import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { changePassword } from './api'

export function PasswordDialog({ close, changed }: { close: () => void; changed: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  useEffect(() => { dialog.current?.showModal() }, [])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const current = String(values.get('current'))
    const next = String(values.get('next'))
    if (next !== values.get('confirm')) {
      setError('The new passwords do not match.')
      return
    }
    setBusy(true)
    setError('')
    try {
      await changePassword(current, next)
      changed()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The password could not be changed.')
    } finally { setBusy(false) }
  }

  return <dialog ref={dialog} className="panel password-dialog" aria-labelledby="password-title"
    onCancel={event => { event.preventDefault(); if (!busy) close() }}>
    <h2 id="password-title">Change password</h2>
    <form onSubmit={save}>
      {error && <p role="alert" className="feedback error">{error}</p>}
      <label>Current password<input type="password" name="current" autoComplete="current-password" required maxLength={1024} autoFocus /></label>
      <label>New password<input type="password" name="next" autoComplete="new-password" required maxLength={1024} /></label>
      <label>Confirm new password<input type="password" name="confirm" autoComplete="new-password" required maxLength={1024} /></label>
      <div className="filter-actions"><button className="primary" disabled={busy}>Save password</button>
        <button type="button" className="quiet bordered" disabled={busy} onClick={close}>Cancel</button></div>
    </form>
  </dialog>
}
