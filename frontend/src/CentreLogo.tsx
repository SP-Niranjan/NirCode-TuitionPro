import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { authorizedResponse, request } from './api'

export function CentreLogo({ centre, manage = false, changed }: { centre: string; manage?: boolean; changed?: (hasLogo: boolean) => void }) {
  const path = 'centres/' + centre + '/logo/'
  const [version, setVersion] = useState(0)
  const [url, setUrl] = useState('')
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    let active = true
    let objectUrl = ''
    setUrl('')
    authorizedResponse(path).then(response => response.blob()).then(blob => {
      if (active) { objectUrl = URL.createObjectURL(blob); setUrl(objectUrl) }
    }).catch(() => { /* A centre can have no logo. */ })
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [path, version])

  async function change(action: 'POST' | 'DELETE', form?: HTMLFormElement) {
    setBusy(true); setError(''); setNotice('')
    try {
      await request(path, { method: action, body: form ? new FormData(form) : undefined })
      form?.reset()
      changed?.(action === 'POST')
      setVersion(value => value + 1)
      setNotice(action === 'POST' ? 'Centre logo saved.' : 'Centre logo removed.')
    } catch (err) { setError(err instanceof Error ? err.message : 'Logo update failed.') }
    finally { setBusy(false) }
  }

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void change('POST', event.currentTarget)
  }

  return manage ? <section className="panel">
    <h2>Centre logo</h2>
    {url && <img className="centre-logo" src={url} alt="Centre logo" />}
    {notice && <p role="status">{notice}</p>}
    {error && <p role="alert" className="feedback error">{error}</p>}
    <form onSubmit={upload}>
      <label>Logo file<input name="photo" type="file" accept="image/jpeg,image/png" required disabled={busy} /></label>
      <button className="quiet bordered" disabled={busy}>Upload centre logo</button>
    </form>
    {url && <button type="button" className="quiet bordered" disabled={busy}
      onClick={() => { if (window.confirm('Remove the centre logo?')) void change('DELETE') }}>Remove centre logo</button>}
  </section> : url ? <img className="centre-logo" src={url} alt="Centre logo" /> : null
}
