import { authorizedResponse, request } from './api'

export type Cell = string | number | boolean | null
export type Metric = { label: string; value: Cell; money?: boolean; percent?: boolean }
export type ChartData = { title: string; labels: string[]; money: boolean
  series: { label: string; values: (string | number)[] }[] }
export type Activity = { title: string; headers: string[]; money?: number[]; rows: Cell[][] }
export type DashboardData = { month: string; date: string; metrics: Metric[]; charts: ChartData[]; activity: Activity[] }
export type Catalog = { reports: { id: string; label: string; category: string }[]
  batches: { id: number; name: string }[]; standards: string[]; today: string }
export type Report = { columns: Record<string, string>; results: Record<string, Cell>[]; sortable: string[]
  summary: Metric[]; count: number; previous: string | null; next: string | null }
export type Platform = { centres: { total: number; active: number }; previous: string | null; next: string | null
  results: { id: string; name: string; is_active: boolean; active_students: number }[] }

export function analyticsApi(centre: string) {
  const base = 'centres/' + centre + '/analytics/'
  const json = (data: object) => ({ method: 'POST', body: JSON.stringify(data) })
  return {
    catalog: () => request<Catalog>(base + 'catalog/'),
    dashboard: (filters: object) => request<DashboardData>(base + 'dashboard/', json(filters)),
    report: (kind: string, filters: object, page: number) =>
      request<Report>(base + 'reports/' + kind + '/?page=' + page, json(filters)),
    export: async (kind: string, filters: object, extension: string) =>
      (await authorizedResponse(base + 'reports/' + kind + '/export/' + extension + '/', json(filters))).blob(),
  }
}

export const platformAnalytics = (page: number) => request<Platform>('platform/dashboard/?page=' + page)
export type Api = ReturnType<typeof analyticsApi>

export function reportFilters(fields: FormData) {
  const filters: Record<string, string> = {}
  for (const [key, value] of fields) {
    if (typeof value !== 'string' || !value.trim()) continue
    filters[key] = key === 'month' ? value + '-01' : value.trim()
  }
  return filters
}
