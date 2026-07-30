import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router'
import { ApiError, api } from '@/api/client'
import type { AssetUpdateInput } from '@/api/types'
import { CarFields } from '@/components/CarFields'
import { PageHeader } from '@/components/PageHeader'
import { Button } from '@/components/ui/Button'
import { ConfirmDialog } from '@/components/ui/ConfirmDialog'
import { Alert, LoadingState } from '@/components/ui/Feedback'
import {
  EMPTY_CAR_FORM,
  carDetailsFromForm,
  carFormFromAsset,
  type CarFormValues,
} from '@/lib/carForm'
import { useAsync } from '@/lib/useAsync'
import form from './CarForm.module.css'

export function EditCarScreen() {
  const { assetId } = useParams()
  const navigate = useNavigate()
  const id = Number(assetId)

  const asset = useAsync(() => api.assets.get(id), [id])

  const [values, setValues] = useState<CarFormValues>(EMPTY_CAR_FORM)
  const [error, setError] = useState<string | null>(null)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)

  const [confirming, setConfirming] = useState(false)
  const [archiveError, setArchiveError] = useState<string | null>(null)
  const [archiving, setArchiving] = useState(false)

  useEffect(() => {
    if (asset.data) setValues(carFormFromAsset(asset.data))
  }, [asset.data])

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError(null)
    setFieldErrors({})
    setSaving(true)

    const payload: AssetUpdateInput = {
      name: values.name.trim(),
      notes: values.notes.trim() || null,
      car_details: carDetailsFromForm(values),
    }

    try {
      await api.assets.update(id, payload)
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

  async function toggleArchived(archive: boolean) {
    setArchiving(true)
    setArchiveError(null)
    try {
      if (archive) {
        await api.assets.archive(id)
        navigate('/')
      } else {
        await api.assets.update(id, { active: true })
        setConfirming(false)
        asset.reload()
      }
    } catch (caught) {
      setArchiveError(
        caught instanceof ApiError ? caught.message : 'Could not update this car. Try again.',
      )
    } finally {
      setArchiving(false)
    }
  }

  if (asset.loading && !asset.data) return <LoadingState />
  if (asset.error) return <Alert onRetry={asset.reload}>{asset.error}</Alert>
  if (!asset.data) return null

  const car = asset.data
  const archived = !car.active

  return (
    <>
      <PageHeader
        title={`Edit ${car.name}`}
        subtitle="The odometer is changed from the car's page, where the reading is checked."
        back={{ to: `/assets/${id}`, label: car.name }}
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
            autoFocus
          />
        </section>

        <div className={form.footer}>
          <Button onClick={() => navigate(`/assets/${id}`)}>Cancel</Button>
          <Button type="submit" variant="primary" loading={saving}>
            Save changes
          </Button>
        </div>
      </form>

      <section className={`${form.section} ${form.dangerZone}`}>
        <div className={form.dangerRow}>
          <div>
            <h2>{archived ? 'Restore this car' : 'Archive this car'}</h2>
            <p className={form.dangerText}>
              {archived
                ? 'It will reappear on the dashboard and its schedules will be tracked again.'
                : 'It comes off the dashboard, but its history and schedules are kept and it can be restored later.'}
            </p>
          </div>
          <div className={form.dangerAction}>
            <Button
              variant={archived ? 'primary' : 'danger'}
              onClick={() => (archived ? void toggleArchived(false) : setConfirming(true))}
              loading={archived && archiving}
            >
              {archived ? 'Restore' : 'Archive'}
            </Button>
          </div>
        </div>
        {archived && archiveError && <p className={form.dangerText}>{archiveError}</p>}
      </section>

      <ConfirmDialog
        open={confirming}
        title={`Archive ${car.name}?`}
        message="Its maintenance history and schedules are kept, and you can restore it from this page at any time."
        confirmLabel="Archive"
        loading={archiving}
        error={archiveError}
        onConfirm={() => void toggleArchived(true)}
        onCancel={() => {
          setConfirming(false)
          setArchiveError(null)
        }}
      />
    </>
  )
}
