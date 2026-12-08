import { authorizedResponse, request } from './api'

export const statuses = ['present', 'absent', 'late', 'leave'] as const
export type Status = typeof statuses[number]
export type Student = { student: string; full_name: string; code: string; standard: string }
export type Mark = { id: number; status: Status; remarks: string; version: number }
export type Session = { id: number; date: string; batch: string; start_time: string; end_time: string }
export type Day = {
  instructional: boolean; sessions: Session[]; roster: Student[]
  marks: (Student & Mark & { session: number })[]
}
export type Summary = Record<Status, number> & { percentage: string | null }
export type ReportEntry = (Student & Mark & Omit<Session, 'id'>) | (Summary & { label: string })
export type Report = { results: ReportEntry[]; count: number; next: string | null; previous: string | null; summary: Summary }

export function attendanceApi(centre: string) {
  const base = 'centres/' + centre + '/attendance/'
  const json = (body: object) => ({ method: 'POST', body: JSON.stringify(body) })
  const scope = (student?: string) => student ? 'students/' + student + '/' : 'reports/'
  return {
    setup: () => request<{ today: string; batches: { id: number; name: string; start_time: string; end_time: string }[]; standards: string[] }>(base + 'setup/'),
    today: () => request<Summary & { date: string }>(base + 'today/'),
    day: (values: Record<string, string>) => request<Day>(base + 'sessions/?' + new URLSearchParams(values)),
    mark: (values: object) => request<{ created: number; session: Session }>(base + 'sessions/', json(values)),
    correct: (id: number, values: object) => request<Mark>(base + 'records/' + id + '/correct/', json(values)),
    corrections: (id: number) => request<{ reason: string; before: Pick<Mark, 'status' | 'remarks'>;
      after: Pick<Mark, 'status' | 'remarks'>; created_at: string }[]>(base + 'records/' + id + '/corrections/'),
    report: (filters: object, page: number, student?: string) =>
      request<Report>(base + scope(student) + '?page=' + page, json(filters)),
    export: async (filters: object, extension: string, student?: string) =>
      (await authorizedResponse(base + scope(student) + 'export/' + extension + '/', json(filters))).blob(),
  }
}
export type Api = ReturnType<typeof attendanceApi>
export type Setup = Awaited<ReturnType<Api['setup']>>
export const statusLabel = (status: Status) => status[0].toUpperCase() + status.slice(1)
export const percentageLabel = (value: string | null) => value === null ? '—' : value + '%'
