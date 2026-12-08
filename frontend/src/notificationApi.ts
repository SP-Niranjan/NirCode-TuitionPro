import { request } from './api'

export const stateLabels = {
  prepared: 'Prepared', opened: 'WhatsApp opened', sent: 'Manually reported sent', delivered: 'Delivery confirmed',
}
export type State = keyof typeof stateLabels
export const categories = ['fee', 'attendance', 'payment', 'announcement'] as const
export type Template = { id: number; name: string; category: string; language: string; body: string; active: boolean }
export type Kind = { id: string; name: string; category: string }
export type Candidate = { source: string; student: string; name: string; code: string; standard: string
  amount?: string; date?: string; period?: string }
export type Guardian = { id: number; name: string; relationship: string; phone: string | null }
export type Notice = {
  id: number; student: string; student_name: string; student_code: string; guardian_name: string
  kind: string; template: string; status: State; prepared_at: string; prepared_by: string | null
  initiated_by: string | null; opened_at: string | null; sent_at: string | null; delivered_at: string | null
}
export type Preview = Notice & { phone: string; message: string; duplicate?: boolean }
export type Page<T> = { results: T[]; count: number; previous: string | null; next: string | null }
export type Setup = { kinds: Kind[]; templates: Template[]; variables: Record<string, string[]>
  batches: { id: number; name: string }[]; standards: string[]; totals: Record<State, number> }

export function notificationApi(centre: string) {
  const base = 'centres/' + centre + '/notifications/'
  const json = (body: object, method = 'POST') => ({ method, body: JSON.stringify(body) })
  const detail = (id: number) => base + 'history/' + id + '/'
  return {
    setup: () => request<Setup>(base + 'setup/'),
    candidates: (filters: object, page: number) => request<Page<Candidate>>(base + 'candidates/?page=' + page, json(filters)),
    guardians: (student: string, kind: string) => request<Guardian[]>(base + 'guardians/' + student + '/' + kind + '/'),
    prepare: (data: object) => request<{ prepared: Preview[]; skipped: { source: string; reason: string }[] }>(base + 'prepare/', json(data)),
    history: (filters: object, page: number) => request<Page<Notice>>(base + 'history/?page=' + page, json(filters)),
    detail: (id: number) => request<Preview>(detail(id)),
    open: (id: number, reviewed: boolean) => request<Notice & { url: string }>(detail(id) + 'open/', json({ reviewed })),
    sent: (id: number) => request<Notice>(detail(id) + 'sent/', json({ reviewed: true })),
    template: (data: object, id?: number) => request<Template>(base + 'templates/' + (id ? id + '/' : ''), json(data, id ? 'PATCH' : 'POST')),
  }
}

export type Api = ReturnType<typeof notificationApi>

export function formFilters(form: HTMLFormElement) {
  const fields = Object.fromEntries([...new FormData(form)].filter(([, value]) => Boolean(value)))
  if (fields.period) fields.period = String(fields.period) + '-01'
  return fields
}
