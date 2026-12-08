export type Role = 'super_admin' | 'administrator' | 'teacher' | 'accountant'
export type Centre = { id: string; name: string; slug: string }
export type Workspace = Centre & { role: Role }
export type Account = { username: string; platformRole: 'super_admin' | null; centres: Centre[] }

let access = ''
let csrf = ''
let refresh: Promise<boolean> | undefined

class ApiError extends Error {
  constructor(readonly status: number, message: string) { super(message) }
}

async function read<T>(response: Response): Promise<T> {
  if (response.ok) return response.status === 204 ? undefined as T : response.json()
  const error = await response.json().catch(() => ({}))
  throw new ApiError(response.status, error.detail ?? error.name?.[0] ?? 'The request could not be completed.')
}

async function session<T>(route: string, data: object = {}): Promise<T> {
  if (!csrf) {
    const response = await fetch('/api/auth/csrf/')
    csrf = (await read<{ csrfToken: string }>(response)).csrfToken
  }
  const response = await fetch('/api/auth/' + route + '/', {
    method: 'POST',
    headers: { 'X-CSRFToken': csrf, 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (response.status === 403) csrf = ''
  return read<T>(response)
}

export function restore(): Promise<boolean> {
  refresh ??= session<{ access: string }>('refresh')
    .then(token => { access = token.access; return true })
    .catch(error => {
      access = ''
      if (error instanceof ApiError && error.status === 401) return false
      throw error
    })
    .finally(() => { refresh = undefined })
  return refresh
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const send = () => fetch('/api/' + path, {
    ...init, headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + access },
  })
  let response = await send()
  if (response.status === 401) {
    if (await restore()) response = await send()
    else window.dispatchEvent(new Event('session-expired'))
  }
  return read<T>(response)
}

export const account = () => request<Account>('me/')
export const centre = (id: string) => request<Workspace>('centres/' + id + '/')
export const rename = (id: string, name: string) => request<Workspace>('centres/' + id + '/', {
  method: 'PATCH', body: JSON.stringify({ name }),
})

export async function login(username: string, password: string) {
  access = (await session<{ access: string }>('login', { username, password })).access
  return account()
}

export async function logout() {
  await session('logout')
  access = ''
}
