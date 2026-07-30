import { TextAreaField, TextField } from '@/components/ui/Field'
import type { CarFormValues } from '@/lib/carForm'
import styles from './CarFields.module.css'

interface CarFieldsProps {
  values: CarFormValues
  onChange: (changes: Partial<CarFormValues>) => void
  errors: Record<string, string>
  /** The add form seeds the odometer; editing one goes through its own endpoint. */
  showMeter?: boolean
  autoFocus?: boolean
}

export function CarFields({
  values,
  onChange,
  errors,
  showMeter = false,
  autoFocus = false,
}: CarFieldsProps) {
  return (
    <div className={styles.grid}>
      <TextField
        label="Name"
        value={values.name}
        onChange={(e) => onChange({ name: e.target.value })}
        hint="What you call it day to day"
        placeholder="Pilot"
        error={errors.name}
        required
        autoFocus={autoFocus}
      />
      <TextField
        label="Year"
        type="number"
        value={values.year}
        onChange={(e) => onChange({ year: e.target.value })}
        min={1900}
        max={2100}
        placeholder="2015"
        error={errors['car_details.year']}
        required
      />
      <TextField
        label="Make"
        value={values.make}
        onChange={(e) => onChange({ make: e.target.value })}
        placeholder="Honda"
        error={errors['car_details.make']}
        required
      />
      <TextField
        label="Model"
        value={values.model}
        onChange={(e) => onChange({ model: e.target.value })}
        placeholder="Pilot"
        error={errors['car_details.model']}
        required
      />
      {showMeter && (
        <TextField
          label="Current odometer"
          type="number"
          value={values.meterReading}
          onChange={(e) => onChange({ meterReading: e.target.value })}
          min={0}
          suffix="mi"
          optional
          hint="Leave blank if you'll add it later"
          error={errors.current_meter_reading}
        />
      )}
      <TextField
        label="License plate"
        value={values.plate}
        onChange={(e) => onChange({ plate: e.target.value })}
        optional
        error={errors['car_details.license_plate']}
      />
      <TextField
        label="VIN"
        value={values.vin}
        onChange={(e) => onChange({ vin: e.target.value })}
        maxLength={17}
        optional
        error={errors['car_details.vin']}
      />
      <TextField
        label="Purchase date"
        type="date"
        value={values.purchaseDate}
        onChange={(e) => onChange({ purchaseDate: e.target.value })}
        optional
        error={errors['car_details.purchase_date']}
      />
      <TextField
        label="Odometer at purchase"
        type="number"
        value={values.purchaseOdometer}
        onChange={(e) => onChange({ purchaseOdometer: e.target.value })}
        min={0}
        suffix="mi"
        optional
        error={errors['car_details.purchase_odometer']}
      />
      <div className={styles.wide}>
        <TextAreaField
          label="Notes"
          value={values.notes}
          onChange={(e) => onChange({ notes: e.target.value })}
          rows={3}
          optional
          error={errors.notes}
        />
      </div>
    </div>
  )
}
