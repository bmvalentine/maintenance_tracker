import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ApiError, api } from '@/api/client'
import type { DueRule, MaintenanceSchedule, ScheduleInput, ScheduleUpdateInput } from '@/api/types'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { SelectField, TextField } from '@/components/ui/Field'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import { formatDate, formatNumber } from '@/lib/format'
import { useAsync } from '@/lib/useAsync'
import fields from '@/components/CarFields.module.css'
import form from './CarForm.module.css'

const DUE_RULE_LABEL: Record<DueRule, string> = {
  whichever_first: 'Mileage or time, whichever comes first',
  meter_only: 'Mileage only',
  time_only: 'Time only',
}

const AUTOMATIC = 'auto'

function usesMeter(rule: DueRule): boolean {
  return rule === 'meter_only' || rule === 'whichever_first'
}

function usesDays(rule: DueRule): boolean {
  return rule === 'time_only' || rule === 'whichever_first'
}

interface ScheduleFormValues {
  serviceTypeId: string
  dueRule: DueRule
  intervalMeter: string
  intervalDays: string
  lastPerformedDate: string
  lastPerformedMeter: string
  /** Either `AUTOMATIC`, or the id of a record pinned by hand (§4.5). */
  link: string
}

function valuesFromSchedule(schedule: MaintenanceSchedule): ScheduleFormValues {
  return {
    serviceTypeId: String(schedule.service_type.id),
    dueRule: schedule.due_rule,
    intervalMeter: schedule.interval_meter === null ? '' : String(schedule.interval_meter),
    intervalDays: schedule.interval_days === null ? '' : String(schedule.interval_days),
    // Only meaningful while nothing is linked, so show them empty when a record
    // is supplying the baseline instead.
    lastPerformedDate: schedule.last_performed_record_id ? '' : (schedule.last_performed_date ?? ''),
    lastPerformedMeter:
      schedule.last_performed_record_id || schedule.last_performed_meter_reading === null
        ? ''
        : String(schedule.last_performed_meter_reading),
    link:
      schedule.manual_link && schedule.last_performed_record_id
        ? String(schedule.last_performed_record_id)
        : AUTOMATIC,
  }
}

export function ScheduleFormScreen() {
  const { assetId, scheduleId } = useParams()
  const navigate = useNavigate()
  const id = Number(assetId)
  const editing = scheduleId !== undefined

  const asset = useAsync(() => api.assets.get(id), [id])
  const serviceTypes = useAsync(() => api.serviceTypes.list())
  const existing = useAsync(() => api.schedules.listForAsset(id), [id])
  const records = useAsync(() => api.records.listForAsset(id, { limit: 100 }), [id])
  const schedule = useAsync(
    () => (editing ? api.schedules.get(Number(scheduleId)) : Promise.resolve(null)),
    [scheduleId],
  )

  const [values, setValues] = useState<ScheduleFormValues>({
    serviceTypeId: '',
    dueRule: 'whichever_first',
    intervalMeter: '',
    intervalDays: '',
    lastPerformedDate: '',
    lastPerformedMeter: '',
    link: AUTOMATIC,
  })

  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [confirmingRemove, setConfirmingRemove] = useState(false)
  const [removeError, setRemoveError] = useState<string | null>(null)
  const [removing, setRemoving] = useState(false)

  useEffect(() => {
    if (schedule.data) setValues(valuesFromSchedule(schedule.data))
  }, [schedule.data])

  function update(changes: Partial<ScheduleFormValues>) {
    setValues((current) => ({ ...current, ...changes }))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setFieldErrors({})
    setSaving(true)

    // The API rejects an interval its rule ignores, so unused ones go as null
    // rather than carrying a stale number through.
    const intervals = {
      interval_meter: usesMeter(values.dueRule) ? Number(values.intervalMeter) : null,
      interval_days: usesDays(values.dueRule) ? Number(values.intervalDays) : null,
    }

    try {
      if (editing) {
        const payload: ScheduleUpdateInput = {
          ...intervals,
          due_rule: values.dueRule,
          last_performed_date: values.lastPerformedDate || null,
          last_performed_meter_reading:
            values.lastPerformedMeter === '' ? null : Number(values.lastPerformedMeter),
          last_performed_record_id: values.link === AUTOMATIC ? null : Number(values.link),
        }
        await api.schedules.update(Number(scheduleId), payload)
      } else {
        const payload: ScheduleInput = {
          ...intervals,
          service_type_id: Number(values.serviceTypeId),
          due_rule: values.dueRule,
          last_performed_date: values.lastPerformedDate || null,
          last_performed_meter_reading:
            values.lastPerformedMeter === '' ? null : Number(values.lastPerformedMeter),
        }
        await api.schedules.create(id, payload)
      }
      navigate(`/assets/${id}`)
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

  async function handleRemove() {
    setRemoving(true)
    setRemoveError(null)
    try {
      await api.schedules.deactivate(Number(scheduleId))
      navigate(`/assets/${id}`)
    } catch (caught) {
      setRemoveError(
        caught instanceof ApiError ? caught.message : 'Could not remove this schedule. Try again.',
      )
      setRemoving(false)
    }
  }

  if (asset.loading || serviceTypes.loading || existing.loading || schedule.loading) {
    return <LoadingState />
  }
  if (asset.error) return <Alert onRetry={asset.reload}>{asset.error}</Alert>
  if (schedule.error) return <Alert onRetry={schedule.reload}>{schedule.error}</Alert>
  if (!asset.data) return null

  const car = asset.data

  // At most one active schedule per service type is allowed, so the ones already
  // taken are not offered again.
  const taken = new Set((existing.data ?? []).map((s) => s.service_type.id))
  const available = (serviceTypes.data ?? []).filter((type) => !taken.has(type.id))

  const linkedByAuto =
    schedule.data?.last_performed_record_id && !schedule.data.manual_link
      ? schedule.data.last_performed_record_id
      : null
  const baselineIgnored = values.link !== AUTOMATIC || linkedByAuto !== null

  return (
    <>
      <PageHeader
        title={editing ? `Edit ${schedule.data?.service_type.label}` : 'Add a schedule'}
        subtitle={car.name}
        back={{ to: `/assets/${id}`, label: car.name }}
      />

      <form className={form.form} onSubmit={handleSubmit}>
        {error && <Alert>{error}</Alert>}

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>Interval</h2>
          </div>

          <div className={fields.grid}>
            {editing ? (
              <TextField
                label="Service"
                value={schedule.data?.service_type.label ?? ''}
                disabled
                hint="A schedule keeps its service type; remove it and add another to change."
                readOnly
              />
            ) : (
              <SelectField
                label="Service"
                value={values.serviceTypeId}
                onChange={(e) => update({ serviceTypeId: e.target.value })}
                error={fieldErrors.service_type_id}
                required
              >
                <option value="" disabled>
                  Choose a service…
                </option>
                {available.map((type) => (
                  <option key={type.id} value={type.id}>
                    {type.label}
                  </option>
                ))}
              </SelectField>
            )}

            <SelectField
              label="Due by"
              value={values.dueRule}
              onChange={(e) => update({ dueRule: e.target.value as DueRule })}
              error={fieldErrors.due_rule}
            >
              {(Object.keys(DUE_RULE_LABEL) as DueRule[]).map((rule) => (
                <option key={rule} value={rule}>
                  {DUE_RULE_LABEL[rule]}
                </option>
              ))}
            </SelectField>

            {usesMeter(values.dueRule) && (
              <TextField
                label="Every"
                type="number"
                value={values.intervalMeter}
                onChange={(e) => update({ intervalMeter: e.target.value })}
                min={1}
                suffix="mi"
                error={fieldErrors.interval_meter}
                required
              />
            )}

            {usesDays(values.dueRule) && (
              <TextField
                label="And every"
                type="number"
                value={values.intervalDays}
                onChange={(e) => update({ intervalDays: e.target.value })}
                min={1}
                suffix="days"
                error={fieldErrors.interval_days}
                required
              />
            )}
          </div>
        </section>

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>Last performed</h2>
            <p className={form.sectionNote}>
              Without a baseline there is nothing to count from, which is why a new schedule
              shows as needing one. Either point it at a logged service or type in what you
              remember.
            </p>
          </div>

          <div className={fields.grid}>
            {editing && (
              <div className={fields.wide}>
                <SelectField
                  label="Counts against"
                  value={values.link}
                  onChange={(e) => update({ link: e.target.value })}
                  hint={
                    linkedByAuto
                      ? 'Currently following the newest matching service automatically.'
                      : 'Pin a specific service when the automatic match gets it wrong.'
                  }
                >
                  <option value={AUTOMATIC}>Newest matching service (automatic)</option>
                  {(records.data ?? []).map((record) => (
                    <option key={record.id} value={record.id}>
                      {formatDate(record.service_date)} — {record.service_type.label}
                      {record.meter_reading !== null
                        ? ` at ${formatNumber(record.meter_reading)}`
                        : ''}
                    </option>
                  ))}
                </SelectField>
              </div>
            )}

            <TextField
              label="Date"
              type="date"
              value={values.lastPerformedDate}
              onChange={(e) => update({ lastPerformedDate: e.target.value })}
              optional
              disabled={baselineIgnored}
              hint={baselineIgnored ? 'Taken from the linked service instead' : undefined}
              error={fieldErrors.last_performed_date}
            />

            <TextField
              label="Odometer"
              type="number"
              value={values.lastPerformedMeter}
              onChange={(e) => update({ lastPerformedMeter: e.target.value })}
              min={0}
              suffix="mi"
              optional
              disabled={baselineIgnored}
              hint={baselineIgnored ? 'Taken from the linked service instead' : undefined}
              error={fieldErrors.last_performed_meter_reading}
            />
          </div>
        </section>

        <div className={form.footer}>
          <Button onClick={() => navigate(`/assets/${id}`)}>Cancel</Button>
          <Button type="submit" variant="primary" loading={saving}>
            {editing ? 'Save changes' : 'Add schedule'}
          </Button>
        </div>
      </form>

      {editing && (
        <section className={`${form.section} ${form.dangerZone}`}>
          <div className={form.dangerRow}>
            <div>
              <h2>Stop tracking this</h2>
              <p className={form.dangerText}>
                It comes off this car's list and stops appearing on the dashboard. Logged
                services are untouched, and you can add the schedule back later.
              </p>
            </div>
            <div className={form.dangerAction}>
              <Button variant="danger" onClick={() => setConfirmingRemove(true)}>
                Remove
              </Button>
            </div>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={confirmingRemove}
        title={`Stop tracking ${schedule.data?.service_type.label}?`}
        message="The schedule is deactivated rather than deleted, and your logged services are kept."
        confirmLabel="Remove"
        loading={removing}
        error={removeError}
        onConfirm={() => void handleRemove()}
        onCancel={() => {
          setConfirmingRemove(false)
          setRemoveError(null)
        }}
      />
    </>
  )
}
