export type Role = 'super_admin' | 'administrator' | 'teacher' | 'accountant'
export type Centre = { id: string; name: string; slug: string }
export type Workspace = Centre & { role: Role; has_logo: boolean }
export type Account = { username: string; platformRole: 'super_admin' | null; centres: Centre[] }

let access = ''
let generation = 0
let csrf = ''
let refresh: Promise<boolean> | undefined

const apiOrigin = (import.meta.env.VITE_API_ORIGIN ?? '').replace(/\/$/, '')
const apiBase = apiOrigin + '/api/'
export const platformAdminUrl = apiOrigin + '/admin/'

class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

async function read<T>(response: Response): Promise<T> {
  if (response.ok) {
    if (response.status === 204) return undefined as T
    if (!response.headers.get('Content-Type')?.includes('application/json')) {
      throw new ApiError(response.status, 'The server returned an unexpected response.')
    }
    return response.json()
  }
  const error = await response.json().catch(() => ({}))
  throw new ApiError(response.status, firstMessage(error) ?? 'The request could not be completed.')
}

function firstMessage(value: unknown): string | undefined {
  if (typeof value === 'string') return value
  if (value && typeof value === 'object') {
    for (const entry of Object.values(value)) {
      const message = firstMessage(entry)
      if (message) return message
    }
  }
}

async function session<T>(route: string, data: object = {}): Promise<T> {
  if (!csrf) {
    const response = await fetch(apiBase + 'auth/csrf/', { credentials: 'include', cache: 'no-store' })
    csrf = (await read<{ csrfToken: string }>(response)).csrfToken
  }
  const response = await fetch(apiBase + 'auth/' + route + '/', {
    method: 'POST',
    credentials: 'include',
    cache: 'no-store',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (response.status === 403) csrf = ''
  return read<T>(response)
}

export function restore(): Promise<boolean> {
  if (refresh) return refresh
  const started = generation
  const pending = session<{ access: string }>('refresh')
    .then(token => {
      if (started !== generation) return false
      access = token.access
      return true
    })
    .catch(error => {
      if (started !== generation) return false
      access = ''
      if (error instanceof ApiError && error.status === 401) return false
      throw error
    })
    .finally(() => { if (refresh === pending) refresh = undefined })
  refresh = pending
  return pending
}

async function beginSessionChange() {
  generation += 1
  await refresh?.catch(() => undefined)
  refresh = undefined
}

export async function authorizedResponse(path: string, init: RequestInit = {}): Promise<Response> {
  const started = generation
  const send = () => fetch(apiBase + path, {
    ...init, credentials: 'include', cache: 'no-store', headers: {
      ...(init.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
      Authorization: 'Bearer ' + access,
    },
  })
  let response = await send()
  if (response.status === 401 && generation === started) {
    if (await restore() && generation === started) response = await send()
    else if (generation === started) window.dispatchEvent(new Event('session-expired'))
  }
  if (!response.ok) await read(response)
  return response
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  return read<T>(await authorizedResponse(path, init))
}

export const account = () => request<Account>('me/')
export const centre = (id: string) => request<Workspace>('centres/' + id + '/')
export const rename = (id: string, name: string) => request<Workspace>('centres/' + id + '/', {
  method: 'PATCH', body: JSON.stringify({ name }),
})

export async function login(username: string, password: string) {
  await beginSessionChange()
  access = (await session<{ access: string }>('login', { username, password })).access
  return account()
}

export async function logout() {
  await beginSessionChange()
  await session('logout')
  access = ''
}

export async function changePassword(current: string, next: string) {
  await beginSessionChange()
  await request<void>('auth/password/', {
    method: 'POST', body: JSON.stringify({ current_password: current, new_password: next }),
  })
  access = ''
}
