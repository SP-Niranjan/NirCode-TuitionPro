import { useId, useState } from 'react'
import type { FormEvent } from 'react'
import { statuses } from './studentApi'
import type { Catalog, Guardian, StudentDraft, StudentProfile } from './studentApi'

const emptyGuardian = (): Guardian => ({ name: '', relationship: '', phone: '', alternative_phone: '' })

export function AcademicSelect({ label, name, options, value, required = false }: {
  label: string; name: string; options: { id: string | number; name: string }[]
  value?: string | number; required?: boolean
}) {
  const labelId = useId()
  return <label><span id={labelId}>{label}</span><select aria-labelledby={labelId} name={name} defaultValue={value ?? ''} required={required}>
    <option value="">{required ? 'Select' : 'All'}</option>
    {options.map(option => <option key={option.id} value={option.id}>{option.name}</option>)}
  </select></label>
}

export function StudentForm({ catalog, profile, save, cancel, busy }: {
  catalog: Catalog; profile?: StudentProfile; save: (draft: StudentDraft) => void
  cancel: () => void; busy: boolean
}) {
  const [guardians, setGuardians] = useState<Guardian[]>(profile?.guardians ?? [emptyGuardian()])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const value = (name: string) => String(fields.get(name) ?? '').trim()
    save({
      full_name: value('full_name'), date_of_birth: value('date_of_birth'), gender: value('gender'),
      school_name: value('school_name'), standard: value('standard'), board: value('board'),
      medium: value('medium'), batch: value('batch'), admission_date: value('admission_date'),
      address: value('address'), status: value('status'), remarks: value('remarks'), guardians,
    })
  }

  const inputs = [
    ['Full name', 'full_name', 'text', 160], ['Date of birth', 'date_of_birth', 'date', 0],
    ['Gender', 'gender', 'text', 32], ['School name', 'school_name', 'text', 160],
    ['Admission date', 'admission_date', 'date', 0],
  ] as const
  return <form className="student-form" onSubmit={submit}>
    <fieldset disabled={busy}>
      <legend>Student and enrollment</legend>
      <div className="field-grid">
        {inputs.map(([label, key, type, max]) => <label key={key}>{label}
          <input name={key} type={type} required maxLength={max || undefined} defaultValue={profile?.[key]} />
        </label>)}
        <AcademicSelect label="Standard" name="standard" options={catalog.standards.map(id => ({ id, name: id }))} value={profile?.standard} required />
        <AcademicSelect label="Educational board" name="board" options={catalog.options.filter(option => option.kind === 'board')} value={profile?.board} required />
        <AcademicSelect label="Medium" name="medium" options={catalog.options.filter(option => option.kind === 'medium')} value={profile?.medium} required />
        <AcademicSelect label="Batch" name="batch" options={catalog.batches} value={profile?.batch} required />
        <AcademicSelect label="Status" name="status" options={statuses.map(id => ({ id, name: id }))} value={profile?.status ?? 'active'} required />
      </div>
      {!catalog.batches.length && <p role="status">Create a batch in Academic setup before admitting a student.</p>}
      <label>Residential address<textarea name="address" required maxLength={500} rows={2} defaultValue={profile?.address} /></label>
      <label>Remarks<textarea name="remarks" maxLength={1000} rows={2} defaultValue={profile?.remarks} /></label>
    </fieldset>
    <fieldset disabled={busy}>
      <legend>Guardians</legend>
      {guardians.map((guardian, index) => <fieldset className="guardian-fields" key={index}>
        <legend>{index === 0 ? 'Primary guardian' : 'Guardian ' + (index + 1)}</legend>
        <div className="field-grid">
          {([
            ['Guardian name', 'name', 160], ['Relationship', 'relationship', 50],
            ['Phone number', 'phone', 16], ['Alternative phone', 'alternative_phone', 16],
          ] as const).map(([label, name, max]) => <label key={name}>{label}
            <input value={guardian[name]} required={name !== 'alternative_phone'} maxLength={max}
              type={name.includes('phone') ? 'tel' : 'text'} onChange={event => {
                const value = event.target.value
                setGuardians(previous => previous.map((entry, position) => position === index ? { ...entry, [name]: value } : entry))
              }} />
          </label>)}
        </div>
        {index > 0 && <button className="quiet bordered" type="button"
          onClick={() => setGuardians(previous => previous.filter((_, position) => position !== index))}>Remove guardian</button>}
      </fieldset>)}
      {guardians.length < 5 && <button className="quiet bordered" type="button"
        onClick={() => setGuardians(previous => [...previous, emptyGuardian()])}>Add guardian</button>}
    </fieldset>
    <div className="flex flex-wrap gap-2">
      <button className="primary" disabled={busy || !catalog.batches.length}>{busy ? 'Saving…' : 'Save student'}</button>
      <button className="quiet bordered" disabled={busy} type="button" onClick={cancel}>Cancel</button>
    </div>
  </form>
}
