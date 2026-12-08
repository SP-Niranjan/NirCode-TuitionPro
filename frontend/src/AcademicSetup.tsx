import { useState } from 'react'
import type { FormEvent } from 'react'
import type { AcademicOption, Batch, Catalog } from './studentApi'

const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']

export function batchSchedule(batch: Batch) {
  const days = batch.days.split(',').map(day => weekdays[Number(day) - 1].slice(0, 3)).join(', ')
  return days + ' · ' + batch.start_time.slice(0, 5) + '–' + batch.end_time.slice(0, 5)
}

type Item = { type: 'options'; value?: AcademicOption } | { type: 'batches'; value?: Batch }

export function AcademicSetup({ catalog, save, busy }: {
  catalog: Catalog; save: (type: Item['type'], fields: object, id?: number) => Promise<boolean>; busy: boolean
}) {
  const [item, setItem] = useState<Item>()
  const option = item?.type === 'options' ? item.value : undefined
  const batch = item?.type === 'batches' ? item.value : undefined

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!item) return
    const form = new FormData(event.currentTarget)
    const fields = Object.fromEntries(form)
    if (item.type === 'batches') {
      fields.days = form.getAll('day').join(',')
      delete fields.day
    }
    const payload = item.type === 'batches' ? { ...fields, teacher: fields.teacher || null } : fields
    if (await save(item.type, payload, item.value?.id)) setItem(undefined)
  }

  return <section className="panel">
    <div className="panel-header"><h2>Academic setup</h2>
      <div className="flex flex-wrap gap-2">
        <button className="quiet bordered" type="button" disabled={busy} onClick={() => setItem({ type: 'options' })}>Add board or medium</button>
        <button className="primary" type="button" disabled={busy} onClick={() => setItem({ type: 'batches' })}>Add batch</button>
      </div>
    </div>
    {item && <form className="student-form" key={item.type + ':' + item.value?.id} onSubmit={submit}>
      <fieldset disabled={busy}>
        <legend>{item.value ? 'Edit ' : 'New '}{item.type === 'batches' ? 'batch' : 'academic option'}</legend>
        <div className="field-grid">
          <label>Name<input name="name" required maxLength={80} defaultValue={item.value?.name} /></label>
          {item.type === 'options' ? <label>Category<select name="kind" defaultValue={option?.kind ?? 'board'} disabled={!!option}>
            <option value="board">Educational board</option><option value="medium">Medium</option>
          </select></label> : <>
            <label>Start time<input name="start_time" type="time" required defaultValue={batch?.start_time.slice(0, 5)} /></label>
            <label>End time<input name="end_time" type="time" required defaultValue={batch?.end_time.slice(0, 5)} /></label>
            <label>Assigned teacher<select name="teacher" defaultValue={batch?.teacher ?? ''}>
              <option value="">Unassigned</option>
              {catalog.teachers.map(teacher => <option key={teacher.id} value={teacher.id}>{teacher.user__username}</option>)}
            </select></label>
          </>}
        </div>
        {item.type === 'batches' && <fieldset className="weekday-fields"><legend>Tuition days</legend>
          {weekdays.map((day, index) => <label key={day}>
            <input type="checkbox" name="day" value={index + 1} defaultChecked={batch?.days.split(',').includes(String(index + 1))} />{day}
          </label>)}
        </fieldset>}
        <div className="flex gap-2">
          <button className="primary">Save {item.type === 'batches' ? 'batch' : 'option'}</button>
          <button className="quiet bordered" type="button" onClick={() => setItem(undefined)}>Cancel</button>
        </div>
      </fieldset>
    </form>}
    <div className="catalog-grid">
      <section><h3>Boards and mediums</h3>
        <ul className="catalog-list">{catalog.options.map(value => <li key={value.id}>
          <span>{value.name}<small>{value.kind}</small></span>
          <button className="quiet" type="button" disabled={busy} aria-label={'Edit ' + value.name}
            onClick={() => setItem({ type: 'options', value })}>Edit</button>
        </li>)}</ul>
      </section>
      <section><h3>Batches and tuition timings</h3>
        {!catalog.batches.length && <p>No batches have been created.</p>}
        <ul className="catalog-list">{catalog.batches.map(value => <li key={value.id}>
          <span>{value.name}<small>{batchSchedule(value)} · {value.teacher_name || 'Unassigned'}</small></span>
          <button className="quiet" type="button" disabled={busy} aria-label={'Edit ' + value.name}
            onClick={() => setItem({ type: 'batches', value })}>Edit</button>
        </li>)}</ul>
      </section>
    </div>
  </section>
}
