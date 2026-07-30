import type { Asset, CarDetailsInput } from '@/api/types'

/**
 * Every value is held as a string because that is what an `<input>` gives back,
 * including the numeric ones. They are converted at the edge, in
 * `carDetailsFromForm`, so an empty box stays distinguishable from a zero.
 */
export interface CarFormValues {
  name: string
  year: string
  make: string
  model: string
  vin: string
  plate: string
  purchaseDate: string
  purchaseOdometer: string
  meterReading: string
  notes: string
}

export const EMPTY_CAR_FORM: CarFormValues = {
  name: '',
  year: '',
  make: '',
  model: '',
  vin: '',
  plate: '',
  purchaseDate: '',
  purchaseOdometer: '',
  meterReading: '',
  notes: '',
}

export function carFormFromAsset(asset: Asset): CarFormValues {
  const details = asset.car_details
  return {
    name: asset.name,
    year: details ? String(details.year) : '',
    make: details?.make ?? '',
    model: details?.model ?? '',
    vin: details?.vin ?? '',
    plate: details?.license_plate ?? '',
    purchaseDate: details?.purchase_date ?? '',
    purchaseOdometer:
      details?.purchase_odometer !== null && details?.purchase_odometer !== undefined
        ? String(details.purchase_odometer)
        : '',
    // Not editable on the edit form; the odometer has its own endpoint with a
    // decrease guard.
    meterReading: '',
    notes: asset.notes ?? '',
  }
}

export function carDetailsFromForm(values: CarFormValues): CarDetailsInput {
  return {
    year: Number(values.year),
    make: values.make.trim(),
    model: values.model.trim(),
    vin: values.vin.trim() || null,
    license_plate: values.plate.trim() || null,
    purchase_date: values.purchaseDate || null,
    purchase_odometer: values.purchaseOdometer === '' ? null : Number(values.purchaseOdometer),
  }
}
