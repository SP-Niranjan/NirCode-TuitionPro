import { useEffect, useMemo, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { BarController, BarElement, CategoryScale, Chart, Legend, LinearScale, Tooltip } from 'chart.js'
import { AcademicSelect } from './StudentForm'
import { downloadFile } from './studentApi'
import { rupees } from './billingApi'
import { analyticsApi, platformAnalytics, reportFilters } from './analyticsApi'
import type { Api, Catalog, Cell, ChartData, DashboardData, Metric, Platform, Report } from './analyticsApi'

Chart.register(BarController, BarElement, CategoryScale, LinearScale, Tooltip, Legend)
const colours = ['#128c78', '#4774bf', '#ba6f1e', '#9556a9']
const fail = (err: unknown) => err instanceof Error ? err.message : 'The data could not be loaded.'

export function metricText(metric: Metric) {
  if (metric.value === null) return '—'
  return metric.money ? rupees(String(metric.value))
    : metric.percent ? metric.value + '%' : String(metric.value)
}

function MetricCards({ rows }: { rows: Metric[] }) {
  return <dl className="analytics-metrics">{rows.map(item => <div key={item.label}>
    <dt>{item.label}</dt><dd>{metricText(item)}</dd>
  </div>)}</dl>
}

function FilterFields({ catalog, reports }: { catalog: Catalog; reports?: boolean }) {
  return <div className="field-grid">
    {reports && <label>Search reports<input name="q" maxLength={160} placeholder="Student name or ID" /></label>}
    <label>From date<input name="date_from" type="date" /></label>
    <label>Through date<input name="date_to" type="date" /></label>
    <label>Filter month<input name="month" type="month" /></label>
    <label>Academic year<input name="academic_year" maxLength={9} placeholder="2026-2027" /></label>
    <AcademicSelect label="Filter standard" name="standard" options={catalog.standards.map(id => ({ id, name: id }))} />
    <AcademicSelect label="Filter batch" name="batch" options={catalog.batches} />
  </div>
}

function DataTable({ headers, rows }: { headers: string[]; rows: Cell[][] }) {
  if (!rows.length) return <p className="analytics-empty">No records match this selection.</p>
  return <div className="analytics-table-wrap" tabIndex={0} role="region" aria-label="Results table">
    <table className="analytics-table">
      <thead><tr>{headers.map(header => <th key={header} scope="col">{header}</th>)}</tr></thead>
      <tbody>{rows.map((row, index) => <tr key={index}>{row.map((cell, cellIndex) =>
        <td key={cellIndex}>{cell === null || cell === '' ? '—' : String(cell)}</td>)}</tr>)}</tbody>
    </table>
  </div>
}

function AnalyticsChart({ data, dark }: { data: ChartData; dark: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    if (!canvas.current || !data.labels.length) return
    const colour = dark ? '#c7dadb' : '#33555a'
    const chart = new Chart(canvas.current, {
      type: 'bar',
      data: {
        labels: data.labels,
        datasets: data.series.map((series, index) => ({
          label: series.label, data: series.values.map(Number), backgroundColor: colours[index], borderRadius: 4,
        })),
      },
      options: {
        responsive: true, maintainAspectRatio: false, animation: false, color: colour,
        scales: {
          x: { ticks: { color: colour, maxTicksLimit: 10 }, grid: { display: false } },
          y: { beginAtZero: true, ticks: { color: colour } },
        },
        plugins: {
          legend: { labels: { color: colour } },
          tooltip: { callbacks: { label: context => {
            const series = data.series[context.datasetIndex]
            const amount = series.values[context.dataIndex]
            return series.label + ' · ' + (data.money ? rupees(String(amount)) : amount)
          } } },
        },
      },
    })
    return () => chart.destroy()
  }, [data, dark])
  return <section className="panel analytics-chart"><h3>{data.title}</h3>
    {data.labels.length ? <>
      <div className="analytics-canvas"><canvas ref={canvas} role="img" aria-label={data.title} /></div>
      <details><summary>View chart data</summary>
        <DataTable headers={['Group', ...data.series.map(series => series.label)]}
          rows={data.labels.map((label, i) => [label, ...data.series.map(series =>
            data.money ? rupees(String(series.values[i])) : series.values[i])])} />
      </details>
    </> : <p className="analytics-empty">No data for this selection.</p>}
  </section>
}

function Dashboard({ api, catalog, dark, actions }: {
  api: Api; catalog: Catalog; dark: boolean; actions: { label: string; run: () => void }[]
}) {
  const [filters, setFilters] = useState<object>({})
  const [data, setData] = useState<DashboardData>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setData(undefined); setError('')
    api.dashboard(filters).then(result => { if (active) setData(result) })
      .catch(err => { if (active) setError(fail(err)) })
    return () => { active = false }
  }, [api, filters])
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setFilters(reportFilters(new FormData(event.currentTarget)))
  }
  return <div className="students-workspace">
    <section className="panel">
      <div className="panel-header"><h2>Centre overview</h2>
        <div className="filter-actions">{actions.map(action =>
          <button key={action.label} type="button" className="quiet bordered" onClick={action.run}>{action.label}</button>)}</div>
      </div>
      <form className="student-filters" onSubmit={submit}>
        <FilterFields catalog={catalog} />
        <button className="quiet bordered">Apply dashboard filters</button>
      </form>
      {!data && !error && <p role="status">Loading centre dashboard…</p>}
      {error && <p role="alert" className="feedback error">{error}</p>}
      {data && <><p className="analytics-empty">Billing month {data.month.slice(0, 7)} · Today {data.date}</p>
        <MetricCards rows={data.metrics} /></>}
    </section>
    {data && <>
      <div className="analytics-grid">{data.charts.map(item => <AnalyticsChart key={item.title} data={item} dark={dark} />)}</div>
      <div className="analytics-grid">{data.activity.map(item => <section key={item.title} className="panel">
        <h3>{item.title}</h3><DataTable headers={item.headers} rows={item.rows.map(row =>
          row.map((cell, column) => item.money?.includes(column) && cell !== null ? rupees(String(cell)) : cell))} />
      </section>)}</div>
    </>}
  </div>
}

const moneyColumns = new Set(['received', 'reversed', 'net', 'expected', 'allocated', 'pending', 'amount', 'value'])
function reportCell(key: string, value: Cell) {
  if (value === null) return null
  if (moneyColumns.has(key)) return rupees(String(value))
  if (key === 'percentage') return value + '%'
  return value
}

function Reports({ api, catalog }: { api: Api; catalog: Catalog }) {
  const [kind, setKind] = useState(catalog.reports[0].id)
  const [filters, setFilters] = useState<Record<string, string>>({})
  const [page, setPage] = useState(1)
  const [sort, setSort] = useState('')
  const [result, setResult] = useState<Report>()
  const [error, setError] = useState('')
  const [exporting, setExporting] = useState(false)
  const options = useMemo(() => ({ ...filters, ...(sort ? { sort } : {}) }), [filters, sort])
  useEffect(() => {
    let active = true
    setResult(undefined); setError('')
    api.report(kind, options, page).then(data => { if (active) setResult(data) })
      .catch(err => { if (active) setError(fail(err)) })
    return () => { active = false }
  }, [api, kind, options, page])
  async function exportReport(extension: string) {
    setExporting(true); setError('')
    try {
      downloadFile(await api.export(kind, options, extension), kind + '.' + extension)
    } catch (err) { setError(fail(err)) } finally { setExporting(false) }
  }
  return <section className="panel"><div className="panel-header"><h2>Reports</h2>
    <div className="filter-actions">
      <button type="button" className="quiet bordered" disabled={exporting || !result} onClick={() => void exportReport('csv')}>Export CSV</button>
      <button type="button" className="quiet bordered" disabled={exporting || !result} onClick={() => void exportReport('xlsx')}>Export Excel</button>
    </div></div>
    <label>Report type<select value={kind} onChange={event => { setKind(event.target.value); setSort(''); setPage(1) }}>
      {catalog.reports.map(item => <option key={item.id} value={item.id}>{item.label}</option>)}
    </select></label>
    <form className="student-filters" onSubmit={event => {
      event.preventDefault(); setPage(1); setFilters(reportFilters(new FormData(event.currentTarget)))
    }}>
      <FilterFields catalog={catalog} reports />
      <button className="quiet bordered">Apply report filters</button>
    </form>
    {error && <p role="alert" className="feedback error">{error}</p>}
    {!result && !error && <p role="status">Loading report…</p>}
    {result && <>
      <MetricCards rows={result.summary} />
      <label>Sort report<select value={sort} onChange={e => { setPage(1); setSort(e.target.value) }}>
        <option value="">Default order</option>
        {result.sortable.flatMap(key => [
          <option key={key} value={key}>{result.columns[key]} · Ascending</option>,
          <option key={'-' + key} value={'-' + key}>{result.columns[key]} · Descending</option>,
        ])}
      </select></label>
      <DataTable headers={Object.values(result.columns)} rows={result.results.map(row =>
        Object.keys(result.columns).map(key => reportCell(key, row[key])))} />
      <nav className="pagination" aria-label="Report pages">
        <button className="quiet bordered" type="button" disabled={!result.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page} · {result.count} rows</span>
        <button className="quiet bordered" type="button" disabled={!result.next} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </>}
  </section>
}

export function AnalyticsWorkspace({ centre, mode, dark, actions }: {
  centre: string; mode: 'dashboard' | 'reports'; dark: boolean; actions: { label: string; run: () => void }[]
}) {
  const api = useMemo(() => analyticsApi(centre), [centre])
  const [catalog, setCatalog] = useState<Catalog>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api.catalog().then(value => { if (active) setCatalog(value) }).catch(err => { if (active) setError(fail(err)) })
    return () => { active = false }
  }, [api])
  if (error) return <p role="alert">{error}</p>
  if (!catalog) return <p role="status">Loading analytics…</p>
  return mode === 'dashboard' ? <Dashboard api={api} catalog={catalog} dark={dark} actions={actions} /> : <Reports api={api} catalog={catalog} />
}

export function PlatformOverview() {
  const [page, setPage] = useState(1)
  const [data, setData] = useState<Platform>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    setData(undefined); setError('')
    platformAnalytics(page).then(value => { if (active) setData(value) })
      .catch(err => { if (active) setError(fail(err)) })
    return () => { active = false }
  }, [page])
  return <section className="panel">
    <div className="panel-header"><h2>Platform centre overview</h2>
      <a className="quiet bordered" href="/admin/workspace/centre/">Manage tuition centres</a></div>
    {error && <p role="alert">{error}</p>}
    {!data && !error && <p role="status">Loading platform statistics…</p>}
    {data && <>
      <MetricCards rows={[{ label: 'All centres', value: data.centres.total }, { label: 'Active centres', value: data.centres.active }]} />
      <DataTable headers={['Centre', 'Status', 'Active students']}
        rows={data.results.map(row => [row.name, row.is_active ? 'Active' : 'Inactive', row.active_students])} />
      <nav className="pagination" aria-label="Platform centres">
        <button className="quiet bordered" type="button" disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <button className="quiet bordered" type="button" disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button>
      </nav>
    </>}
  </section>
}
