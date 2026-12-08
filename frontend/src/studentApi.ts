import { request, authorizedResponse } from './api'

export const statuses = ['active', 'inactive', 'discontinued'] as const
export type StudentStatus = typeof statuses[number]
export type AcademicOption = { id: number; kind: 'board' | 'medium'; name: string }
export type Batch = {
  id: number; name: string; days: string; start_time: string; end_time: string
  teacher: number | null; teacher_name: string
}
export type Catalog = {
  standards: string[]; options: AcademicOption[]; batches: Batch[]
  teachers: { id: number; user__username: string }[]
}
export type Guardian = { name: string; relationship: string; phone: string; alternative_phone: string }
export type RosterStudent = {
  id: string; code: string; full_name: string; standard: string; board_name: string
  batch_name: string; status: StudentStatus; archived_at: string | null; primary_phone?: string
}
export type StudentProfile = RosterStudent & {
  date_of_birth?: string; gender?: string; school_name?: string; board?: number
  medium?: number; medium_name?: string; batch?: number; admission_date: string
  address?: string; remarks?: string; guardians?: Guardian[]; has_photo?: boolean
}
export type StudentDraft = {
  full_name: string; date_of_birth: string; gender: string; school_name: string; standard: string
  board: string; medium: string; batch: string; admission_date: string; address: string
  status: string; remarks: string; guardians: Guardian[]
}
export type StudentPage = {
  count: number; next: string | null; previous: string | null; results: RosterStudent[]
}

export function studentApi(centreId: string) {
  const base = 'centres/' + centreId + '/'
  const students = base + 'students/'
  const json = (method: string, data?: object) => ({ method, body: data && JSON.stringify(data) })
  return {
    catalog: () => request<Catalog>(base + 'catalog/'),
    saveCatalog: (type: 'batches' | 'options', data: object, id?: number) =>
      request(base + 'catalog/' + type + '/' + (id ? id + '/' : ''), json(id ? 'PATCH' : 'POST', data)),
    list: (query: string, page: number) => request<StudentPage>(students + 'search/?page=' + page,
      json('POST', Object.fromEntries(new URLSearchParams(query)))),
    profile: (id: string) => request<StudentProfile>(students + id + '/'),
    save: (data: StudentDraft, id?: string) =>
      request<StudentProfile>(students + (id ? id + '/' : ''), json(id ? 'PATCH' : 'POST', data)),
    archive: (id: string) => request<void>(students + id + '/archive/', json('POST')),
    export: (extension: 'csv' | 'xlsx', query: string) =>
      download(students + 'export/' + extension + '/', json('POST', Object.fromEntries(new URLSearchParams(query)))),
    photo: (id: string) => download(students + id + '/photo/'),
    upload: (id: string, file: File) => {
      const body = new FormData()
      body.set('photo', file)
      return request(students + id + '/photo/', { method: 'POST', body })
    },
    removePhoto: (id: string) => request<void>(students + id + '/photo/', { method: 'DELETE' }),
  }
}

async function download(path: string, init?: RequestInit) {
  return (await authorizedResponse(path, init)).blob()
}

export function downloadFile(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export function studentQuery(data: FormData, archived: boolean) {
  const query = new URLSearchParams()
  for (const [name, value] of data) {
    if (typeof value === 'string' && value.trim()) query.set(name, value.trim())
  }
  if (archived) query.set('archived', 'true')
  return query.toString()
}
