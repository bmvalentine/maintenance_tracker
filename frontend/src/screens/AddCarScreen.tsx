import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate } from 'react-router'
import { ApiError, api } from '@/api/client'
import type { AssetCreateInput, ScheduleInput, ScheduleTemplate } from '@/api/types'
import { CarFields } from '@/components/CarFields'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import { EMPTY_CAR_FORM, carDetailsFromForm, type CarFormValues } from '@/lib/carForm'
import { useAsync } from '@/lib/useAsync'
import styles from './AddCarScreen.module.css'
import form from './CarForm.module.css'

/** A template plus the user's edits to it, before the car is saved. */
interface DraftSchedule {
  template: ScheduleTemplate
  enabled: boolean
  intervalMeter: string
  intervalDays: string
}

function toDraft(template: ScheduleTemplate): DraftSchedule {
  return {
    template,
    enabled: true,
    intervalMeter: template.interval_meter?.toString() ?? '',
    intervalDays: template.interval_days?.toString() ?? '',
  }
}

function usesMeter(rule: ScheduleTemplate['due_rule']): boolean {
  return rule === 'meter_only' || rule === 'whichever_first'
}

function usesDays(rule: ScheduleTemplate['due_rule']): boolean {
  return rule === 'time_only' || rule === 'whichever_first'
}

/**
 * Only send the intervals the rule actually uses. The API rejects an interval a
 * rule ignores, so passing a leftover value through would fail validation.
 */
function toScheduleInput(draft: DraftSchedule): ScheduleInput {
  const { due_rule, service_type_id } = draft.template
  return {
    service_type_id,
    due_rule,
    interval_meter: usesMeter(due_rule) ? Number(draft.intervalMeter) : null,
    interval_days: usesDays(due_rule) ? Number(draft.intervalDays) : null,
  }
}

function describeRule(template: ScheduleTemplate): string {
  if (template.due_rule === 'meter_only') return 'by mileage'
  if (template.due_rule === 'time_only') return 'by time'
  return 'whichever comes first'
}

export function AddCarScreen() {
  const navigate = useNavigate()
  const templates = useAsync(() => api.scheduleTemplates.list('car'))

  const [values, setValues] = useState<CarFormValues>(EMPTY_CAR_FORM)
  const [drafts, setDrafts] = useState<DraftSchedule[]>([])
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    if (templates.data) setDrafts(templates.data.map(toDraft))
  }, [templates.data])

  function updateDraft(index: number, changes: Partial<DraftSchedule>) {
    setDrafts((current) =>
      current.map((draft, i) => (i === index ? { ...draft, ...changes } : draft)),
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setFieldErrors({})
    setSaving(true)

    const payload: AssetCreateInput = {
      name: values.name.trim(),
      notes: values.notes.trim() || null,
      current_meter_reading: values.meterReading === '' ? null : Number(values.meterReading),
      car_details: carDetailsFromForm(values),
      schedules: drafts.filter((d) => d.enabled).map(toScheduleInput),
    }

    try {
      const created = await api.assets.create(payload)
      navigate(`/assets/${created.id}`, { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFieldErrors(caught.fieldErrors)
      } else {
        setError('Something went wrong. Please try again.')
      }
      setSaving(false)
    }
  }

  if (templates.loading) return <LoadingState label="Loading schedule templates…" />
  if (templates.error) return <Alert onRetry={templates.reload}>{templates.error}</Alert>

  const enabledCount = drafts.filter((d) => d.enabled).length

  return (
    <>
      <PageHeader
        title="Add a car"
        subtitle="Its maintenance schedules are prefilled below and can be adjusted."
        back={{ to: '/', label: 'Dashboard' }}
      />

      <form className={form.form} onSubmit={handleSubmit}>
        {error && <Alert>{error}</Alert>}

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>Vehicle</h2>
          </div>
          <CarFields
            values={values}
            onChange={(changes) => setValues((current) => ({ ...current, ...changes }))}
            errors={fieldErrors}
            showMeter
            autoFocus
          />
        </section>

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>Maintenance schedules</h2>
            <p className={form.sectionNote}>
              Uncheck anything you don't want to track, or change an interval. You can add, edit,
              and remove schedules later too.
            </p>
          </div>

          <div className={styles.schedules}>
            {drafts.map((draft, index) => {
              const { due_rule, service_type_id, service_type_label } = draft.template
              const checkboxId = `schedule-${service_type_id}`

              return (
                <div
                  key={service_type_id}
                  className={`${styles.schedule} ${draft.enabled ? '' : styles.scheduleOff}`}
                >
                  <div className={styles.scheduleMain}>
                    <input
                      id={checkboxId}
                      type="checkbox"
                      className={styles.checkbox}
                      checked={draft.enabled}
                      onChange={(e) => updateDraft(index, { enabled: e.target.checked })}
                    />
                    <div>
                      <label className={styles.scheduleLabel} htmlFor={checkboxId}>
                        {service_type_label}
                      </label>
                      <div className={styles.scheduleInterval}>{describeRule(draft.template)}</div>
                    </div>
                  </div>

                  <div className={styles.intervals}>
                    {usesMeter(due_rule) && (
                      <>
                        <input
                          type="number"
                          className={styles.intervalInput}
                          value={draft.intervalMeter}
                          min={1}
                          required={draft.enabled}
                          disabled={!draft.enabled}
                          aria-label={`${service_type_label} mileage interval`}
                          onChange={(e) => updateDraft(index, { intervalMeter: e.target.value })}
                        />
                        <span className={styles.unit}>mi</span>
                      </>
                    )}
                    {usesDays(due_rule) && (
                      <>
                        <input
                          type="number"
                          className={styles.intervalInput}
                          value={draft.intervalDays}
                          min={1}
                          required={draft.enabled}
                          disabled={!draft.enabled}
                          aria-label={`${service_type_label} day interval`}
                          onChange={(e) => updateDraft(index, { intervalDays: e.target.value })}
                        />
                        <span className={styles.unit}>days</span>
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </section>

        <div className={form.footer}>
          <span className={form.footerNote}>
            {enabledCount} of {drafts.length} schedules will be created
          </span>
          <Button onClick={() => navigate('/')}>Cancel</Button>
          <Button type="submit" variant="primary" loading={saving}>
            Save car
          </Button>
        </div>
      </form>
    </>
  )
}
