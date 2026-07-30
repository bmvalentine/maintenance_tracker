import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ApiError, api } from '@/api/client'
import type { CoverageType, MaintenanceRecord, RecordInput } from '@/api/types'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { SelectField, TextAreaField, TextField } from '@/components/ui/Field'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import { COVERAGE_LABEL, COVERAGE_ORDER, coveredBySomeoneElse } from '@/lib/coverage'
import { carSubtitle, todayAsDateOnly } from '@/lib/format'
import { useAsync } from '@/lib/useAsync'
import fields from '@/components/CarFields.module.css'
import form from './CarForm.module.css'

interface RecordFormValues {
  serviceDate: string
  serviceTypeId: string
  meterReading: string
  provider: string
  coverageType: CoverageType
  totalCost: string
  campaign: string
  notes: string
}

function valuesFromRecord(record: MaintenanceRecord): RecordFormValues {
  return {
    serviceDate: record.service_date,
    serviceTypeId: String(record.service_type.id),
    meterReading: record.meter_reading === null ? '' : String(record.meter_reading),
    provider: record.provider ?? '',
    coverageType: record.coverage_type,
    totalCost: record.total_cost,
    campaign: record.campaign_or_ro_number ?? '',
    notes: record.notes ?? '',
  }
}

export function RecordFormScreen() {
  const { assetId, recordId, scheduleId } = useParams()
  const navigate = useNavigate()
  const id = Number(assetId)
  const editing = recordId !== undefined
  // Completing a schedule posts to its own endpoint, which links the record to
  // the schedule directly instead of relying on auto-matching by service type.
  const completing = scheduleId !== undefined

  const asset = useAsync(() => api.assets.get(id), [id])
  const serviceTypes = useAsync(() => api.serviceTypes.list())
  const record = useAsync(
    () => (editing ? api.records.get(Number(recordId)) : Promise.resolve(null)),
    [recordId],
  )
  const schedule = useAsync(
    () => (completing ? api.schedules.get(Number(scheduleId)) : Promise.resolve(null)),
    [scheduleId],
  )

  const [values, setValues] = useState<RecordFormValues>({
    serviceDate: todayAsDateOnly(),
    serviceTypeId: '',
    meterReading: '',
    provider: '',
    coverageType: 'out_of_pocket',
    totalCost: '',
    campaign: '',
    notes: '',
  })

  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [confirmingDelete, setConfirmingDelete] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    if (record.data) setValues(valuesFromRecord(record.data))
  }, [record.data])

  useEffect(() => {
    if (schedule.data) {
      setValues((current) => ({ ...current, serviceTypeId: String(schedule.data?.service_type.id) }))
    }
  }, [schedule.data])

  // A service is usually logged at the car's present mileage, so seed it. Only
  // for new records: overwriting a saved reading during an edit would be wrong.
  useEffect(() => {
    if (!editing && asset.data?.current_meter_reading != null) {
      setValues((current) =>
        current.meterReading === ''
          ? { ...current, meterReading: String(asset.data?.current_meter_reading) }
          : current,
      )
    }
  }, [editing, asset.data])

  function update(changes: Partial<RecordFormValues>) {
    setValues((current) => ({ ...current, ...changes }))
  }

  function changeCoverage(coverage: CoverageType) {
    // Someone else paying means the cost is zero far more often than not, so it
    // is prefilled rather than forced (§7).
    const zeroOut = coveredBySomeoneElse(coverage) && values.totalCost === ''
    update({
      coverageType: coverage,
      totalCost: zeroOut ? '0.00' : values.totalCost,
    })
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setFieldErrors({})
    setSaving(true)

    const showsCampaign = coveredBySomeoneElse(values.coverageType)
    const payload: RecordInput = {
      service_date: values.serviceDate,
      meter_reading: values.meterReading === '' ? null : Number(values.meterReading),
      service_type_id: Number(values.serviceTypeId),
      provider: values.provider.trim() || null,
      coverage_type: values.coverageType,
      total_cost: values.totalCost.trim() || '0.00',
      // Hidden fields must not smuggle a stale value through on save.
      campaign_or_ro_number: showsCampaign ? values.campaign.trim() || null : null,
      notes: values.notes.trim() || null,
    }

    try {
      if (editing) {
        await api.records.update(Number(recordId), payload)
      } else if (completing) {
        const { service_type_id: _ignored, ...completion } = payload
        await api.schedules.complete(Number(scheduleId), completion)
      } else {
        await api.records.create(id, payload)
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

  async function handleDelete() {
    setDeleting(true)
    setDeleteError(null)
    try {
      await api.records.remove(Number(recordId))
      navigate(`/assets/${id}`)
    } catch (caught) {
      setDeleteError(
        caught instanceof ApiError ? caught.message : 'Could not delete this record. Try again.',
      )
      setDeleting(false)
    }
  }

  if (asset.loading || serviceTypes.loading || record.loading || schedule.loading) {
    return <LoadingState />
  }
  if (asset.error) return <Alert onRetry={asset.reload}>{asset.error}</Alert>
  if (serviceTypes.error) return <Alert onRetry={serviceTypes.reload}>{serviceTypes.error}</Alert>
  if (record.error) return <Alert onRetry={record.reload}>{record.error}</Alert>
  if (schedule.error) return <Alert onRetry={schedule.reload}>{schedule.error}</Alert>
  if (!asset.data) return null

  const car = asset.data
  const showsCampaign = coveredBySomeoneElse(values.coverageType)
  const title = editing
    ? 'Edit service record'
    : completing
      ? `Log ${schedule.data?.service_type.label ?? 'service'}`
      : 'Log maintenance'

  return (
    <>
      <PageHeader
        title={title}
        subtitle={`${car.name}${carSubtitle(car.car_details) ? ` · ${carSubtitle(car.car_details)}` : ''}`}
        back={{ to: `/assets/${id}`, label: car.name }}
      />

      <form className={form.form} onSubmit={handleSubmit}>
        {error && <Alert>{error}</Alert>}

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>What was done</h2>
          </div>

          <div className={fields.grid}>
            <SelectField
              label="Service"
              value={values.serviceTypeId}
              onChange={(e) => update({ serviceTypeId: e.target.value })}
              error={fieldErrors.service_type_id}
              // Fixed when completing a schedule: the whole point is to record
              // that this particular schedule was carried out.
              disabled={completing}
              hint={completing ? 'Set by the schedule being completed' : undefined}
              required
            >
              <option value="" disabled>
                Choose a service…
              </option>
              {(serviceTypes.data ?? []).map((type) => (
                <option key={type.id} value={type.id}>
                  {type.label}
                </option>
              ))}
            </SelectField>

            <TextField
              label="Date"
              type="date"
              value={values.serviceDate}
              onChange={(e) => update({ serviceDate: e.target.value })}
              max={todayAsDateOnly()}
              error={fieldErrors.service_date}
              required
            />

            <TextField
              label="Odometer"
              type="number"
              value={values.meterReading}
              onChange={(e) => update({ meterReading: e.target.value })}
              min={0}
              suffix="mi"
              hint="Raises the car's odometer if it's higher"
              error={fieldErrors.meter_reading}
              required
            />

            <TextField
              label="Provider"
              value={values.provider}
              onChange={(e) => update({ provider: e.target.value })}
              placeholder="DIY, or the shop's name"
              optional
              error={fieldErrors.provider}
            />
          </div>
        </section>

        <section className={form.section}>
          <div className={form.sectionHead}>
            <h2>What it cost</h2>
          </div>

          <div className={fields.grid}>
            <SelectField
              label="Coverage"
              value={values.coverageType}
              onChange={(e) => changeCoverage(e.target.value as CoverageType)}
              error={fieldErrors.coverage_type}
            >
              {COVERAGE_ORDER.map((coverage) => (
                <option key={coverage} value={coverage}>
                  {COVERAGE_LABEL[coverage]}
                </option>
              ))}
            </SelectField>

            <TextField
              label="Total cost"
              type="number"
              value={values.totalCost}
              onChange={(e) => update({ totalCost: e.target.value })}
              min={0}
              step="0.01"
              prefix="$"
              placeholder="0.00"
              error={fieldErrors.total_cost}
            />

            {showsCampaign && (
              <TextField
                label="Campaign / RO number"
                value={values.campaign}
                onChange={(e) => update({ campaign: e.target.value })}
                optional
                hint="From the recall notice or repair order"
                error={fieldErrors.campaign_or_ro_number}
              />
            )}

            <div className={fields.wide}>
              <TextAreaField
                label="Notes"
                value={values.notes}
                onChange={(e) => update({ notes: e.target.value })}
                rows={3}
                optional
                error={fieldErrors.notes}
              />
            </div>
          </div>
        </section>

        <div className={form.footer}>
          <Button onClick={() => navigate(`/assets/${id}`)}>Cancel</Button>
          <Button type="submit" variant="primary" loading={saving}>
            {editing ? 'Save changes' : 'Log service'}
          </Button>

        </div>
      </form>

      {editing && (
        <section className={`${form.section} ${form.dangerZone}`}>
          <div className={form.dangerRow}>
            <div>
              <h2>Delete this record</h2>
              <p className={form.dangerText}>
                The schedule it counts against will fall back to the next most recent matching
                record. The car's odometer stays where it is.
              </p>
            </div>
            <div className={form.dangerAction}>
              <Button variant="danger" onClick={() => setConfirmingDelete(true)}>
                Delete
              </Button>
            </div>
          </div>
        </section>
      )}

      <ConfirmDialog
        open={confirmingDelete}
        title="Delete this record?"
        message="This cannot be undone. Any schedule linked to it will re-link to the next most recent matching record."
        confirmLabel="Delete"
        loading={deleting}
        error={deleteError}
        onConfirm={() => void handleDelete()}
        onCancel={() => {
          setConfirmingDelete(false)
          setDeleteError(null)
        }}
      />
    </>
  )
}
