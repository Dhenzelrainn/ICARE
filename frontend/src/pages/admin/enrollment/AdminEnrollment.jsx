import { useEffect, useState } from 'react'
import { Button } from '../../../components/ui/button.jsx'
import { Input } from '../../../components/ui/input.jsx'
import { NativeSelect, NativeSelectOption } from '../../../components/ui/native-select.jsx'
import { Tabs, TabsContent, TabsList, TabsTrigger } from '../../../components/ui/tabs.jsx'
import { toast } from '../../../components/ui/toast.jsx'
import {
  changeForm,
  emptyBatch,
  emptyProgram,
  toForm,
  toPayload,
} from '../../../features/admin/enrollment/enrollmentSettings.js'
import { requestJson } from '../../../lib/api.js'
import './AdminEnrollment.css'
import EnrollmentApplications from './EnrollmentApplications.jsx'

const settingsPath = '/api/admin/enrollment/settings'
const newYear = 'new'
const views = [['applications', 'Applications'], ['settings', 'Settings']]

function Field({ id, label, hint, ...props }) {
  return (
    <div className="enrollment-settings__field">
      <label htmlFor={id}>{label}</label>
      <Input id={id} aria-describedby={hint ? `${id}-hint` : undefined} {...props} />
      {hint && <p id={`${id}-hint`}>{hint}</p>}
    </div>
  )
}

function Check({ label, ...props }) {
  return (
    <label className="enrollment-settings__check">
      <input type="checkbox" {...props} />
      <span>{label}</span>
    </label>
  )
}

export function SettingsForm({ year, options, timezone, onSaved }) {
  const [form, setForm] = useState(() => toForm(year))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const set = (field, value) => setForm((current) => changeForm(current, field, value))
  const text = (field) => ({
    id: `settings-${field}`,
    value: form[field],
    onChange: (event) => set(field, event.target.value),
  })
  const setRow = (field, index, key, value) => set(
    field,
    form[field].map((row, at) => (at === index ? { ...row, [key]: value } : row)),
  )
  const removeRow = (field, index) => set(field, form[field].filter((_, at) => at !== index))
  const cell = (field, index, key) => ({
    id: `${field}-${index}-${key}`,
    value: form[field][index][key],
    onChange: (event) => setRow(field, index, key, event.target.value),
  })

  async function save(event) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const { data } = await requestJson(settingsPath, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRF-Token': document.querySelector('meta[name="csrf-token"]')?.content ?? '',
        },
        body: JSON.stringify(toPayload(year, form)),
      })
      await onSaved(data.school_year_id, form.enabled)
    } catch (failure) {
      setError(failure.status ? failure.message : 'The settings were not saved. Try again.')
      setBusy(false)
    }
  }

  return (
    <form className="enrollment-settings__form" onSubmit={save}>
      <div className="enrollment-settings__column">
        <fieldset>
          <legend>Class calendar</legend>
          <div className="enrollment-settings__grid">
            <Field label="School year" required maxLength={50} placeholder="2026-2027" {...text('name')} />
            <Field label="First day of classes" type="date" required {...text('starts_on')} />
            <Field label="Last day of classes" type="date" required {...text('ends_on')} />
          </div>
        </fieldset>

        <fieldset>
          <legend>Enrollment window</legend>
          <p>Times are in {timezone}.</p>
          <div className="enrollment-settings__grid">
            <Field label="Opens" type="datetime-local" required {...text('opens_at')} />
            <Field label="Closes" type="datetime-local" required {...text('closes_at')} />
          </div>
        </fieldset>

        <fieldset>
          <legend>Requirements</legend>
          <p>A missing document does not block an application. It is flagged for review.</p>
          {['document', 'verification'].map((kind) => (
            <div key={kind} role="group" aria-labelledby={`requirements-${kind}`}>
              <h2 id={`requirements-${kind}`}>
                {kind === 'document' ? 'Documents' : 'Checks done by the Admin'}
              </h2>
              {options.filter((option) => option.kind === kind).map((option) => (
                <Check
                  key={option.code}
                  label={option.label}
                  checked={form.requirements.includes(option.code)}
                  onChange={(event) => set('requirements', event.target.checked
                    ? [...form.requirements, option.code]
                    : form.requirements.filter((code) => code !== option.code))}
                />
              ))}
            </div>
          ))}
        </fieldset>
      </div>

      <div className="enrollment-settings__column">
        <fieldset>
          <legend>Age eligibility</legend>
          <div className="enrollment-settings__grid">
            <Field
              label="Age cutoff date"
              type="date"
              required
              hint="Age is counted in completed months on this date."
              {...text('age_cutoff_on')}
            />
            <Field
              label="Contact for eligibility questions"
              maxLength={200}
              hint="Shown to guardians whose child is outside the age range."
              {...text('eligibility_contact')}
            />
          </div>
          <h2>Age programs</h2>
          {form.programs.length === 0 && <p>No programs yet. Enrollment cannot open without one.</p>}
          {form.programs.map((program, index) => (
            <div className="enrollment-settings__row" key={index}>
              <Field label="Program name" required maxLength={100} {...cell('programs', index, 'name')} />
              <Field label="From (months)" type="number" min="0" required {...cell('programs', index, 'min_age_months')} />
              <Field label="To (months)" type="number" min="0" required {...cell('programs', index, 'max_age_months')} />
              <button
                type="button"
                className="enrollment-settings__secondary"
                aria-label={`Remove program ${program.name || index + 1}`}
                onClick={() => removeRow('programs', index)}
              >
                Remove
              </button>
            </div>
          ))}
          <button
            type="button"
            className="enrollment-settings__secondary"
            onClick={() => set('programs', [...form.programs, emptyProgram])}
          >
            Add program
          </button>
        </fieldset>

        <fieldset>
          <legend>Batches and capacity</legend>
          {form.batches.length === 0 && <p>No batches yet for this school year.</p>}
          {form.batches.map((batch, index) => (
            <div className="enrollment-settings__row" key={batch.id ?? index}>
              <Field label="Section" required maxLength={100} disabled={Boolean(batch.id)} {...cell('batches', index, 'section')} />
              <Field label="Batch name" required maxLength={100} disabled={Boolean(batch.id)} {...cell('batches', index, 'name')} />
              <div className="enrollment-settings__field">
                <label htmlFor={`batches-${index}-session_period`}>Session</label>
                <NativeSelect {...cell('batches', index, 'session_period')}>
                  <NativeSelectOption value="">Unassigned</NativeSelectOption>
                  <NativeSelectOption value="AM">AM</NativeSelectOption>
                  <NativeSelectOption value="PM">PM</NativeSelectOption>
                </NativeSelect>
              </div>
              <Field label="Capacity" type="number" min="0" max="1000" {...cell('batches', index, 'capacity')} />
              {!batch.id && (
                <button
                  type="button"
                  className="enrollment-settings__secondary"
                  aria-label={`Remove new batch ${batch.name || index + 1}`}
                  onClick={() => removeRow('batches', index)}
                >
                  Remove
                </button>
              )}
            </div>
          ))}
          <button
            type="button"
            className="enrollment-settings__secondary"
            onClick={() => set('batches', [...form.batches, emptyBatch])}
          >
            Add batch
          </button>
        </fieldset>

        <fieldset>
          <legend>Public portal</legend>
          <Check
            label="The municipality has confirmed the age cutoff, eligibility rules, accepted documents and enrollment procedures."
            checked={form.confirmed}
            onChange={(event) => set('confirmed', event.target.checked)}
          />
          <Check
            label="Open enrollment during the window above"
            checked={form.enabled}
            onChange={(event) => set('enabled', event.target.checked)}
          />
          <p>Guardians can check age eligibility, verify an email and send an application. Uploading files is not available yet.</p>
        </fieldset>
      </div>

      {error && <p className="enrollment-settings__error" role="alert">{error}</p>}
      <Button type="submit" variant="ghost" className="enrollment-settings__save" disabled={busy}>
        {busy ? 'Saving settings' : 'Save settings'}
      </Button>
    </form>
  )
}

export default function AdminEnrollment() {
  const [view, setView] = useState('applications')
  const [data, setData] = useState(null)
  const [failed, setFailed] = useState(false)
  const [selected, setSelected] = useState(null)

  useEffect(() => {
    const controller = new AbortController()
    requestJson(settingsPath, { signal: controller.signal })
      .then(({ data: loaded }) => {
        setData(loaded)
        setSelected(loaded.years[0]?.school_year_id ?? newYear)
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true)
      })
    return () => controller.abort()
  }, [])

  async function saved(schoolYearId, enabled) {
    try {
      setData((await requestJson(settingsPath)).data)
    } catch {
      setFailed(true)
      return
    }
    setSelected(schoolYearId)
    toast.add({
      id: 'enrollment-settings',
      type: 'success',
      title: enabled
        ? 'Settings saved. Enrollment is open during the window.'
        : 'Settings saved. Enrollment is closed.',
      priority: 'low',
    })
  }

  const year = data?.years.find((item) => item.school_year_id === selected) ?? null

  return (
    <section className="enrollment-settings" aria-labelledby="enrollment-settings-heading">
      <header className="page-header portal-page-heading">
        <h1 id="enrollment-settings-heading">Enrollment</h1>
        <p>
          Applications from the <a href="/enroll">public enrollment page</a>. Approving one reserves a slot in a batch.
          Student records and accounts are not created yet.
        </p>
      </header>
      <Tabs className="enrollment-views" value={view} onValueChange={setView}>
        <TabsList variant="line" aria-label="Enrollment views">
          {views.map(([key, label]) => (
            <TabsTrigger key={key} value={key}>{label}</TabsTrigger>
          ))}
        </TabsList>
        <TabsContent value="applications">
          <EnrollmentApplications />
        </TabsContent>
        {/* Kept mounted, so unsaved settings survive a look at the queue. */}
        <TabsContent value="settings" keepMounted>
          {failed && (
            <p className="enrollment-settings__error" role="alert">
              Enrollment settings are unavailable right now. Refresh the page.
            </p>
          )}
          {!failed && !selected && <p role="status">Loading enrollment settings.</p>}
          {!failed && selected && (
            <>
              {data.years.length > 0 && (
                <div className="enrollment-settings__field enrollment-settings__year">
                  <label htmlFor="settings-year">Settings for</label>
                  <NativeSelect
                    id="settings-year"
                    value={selected}
                    onChange={(event) => setSelected(event.target.value)}
                  >
                    {data.years.map((item) => (
                      <NativeSelectOption key={item.school_year_id} value={item.school_year_id}>
                        {item.name}
                      </NativeSelectOption>
                    ))}
                    <NativeSelectOption value={newYear}>New school year</NativeSelectOption>
                  </NativeSelect>
                </div>
              )}
              <SettingsForm
                // A new revision reloads the form with what the database kept.
                key={`${selected}-${year?.revision ?? 0}`}
                year={year}
                options={data.requirement_options}
                timezone={data.timezone}
                onSaved={saved}
              />
            </>
          )}
        </TabsContent>
      </Tabs>
    </section>
  )
}
