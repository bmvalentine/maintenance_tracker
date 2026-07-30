import { useId, useState } from 'react'
import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from 'react'
import styles from './Field.module.css'

interface FieldShellProps {
  label: string
  hint?: string
  error?: string
  optional?: boolean
  children: (props: { id: string; describedBy: string | undefined; invalid: boolean }) => ReactNode
}

function FieldShell({ label, hint, error, optional, children }: FieldShellProps) {
  const id = useId()
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [error ? errorId : null, hint ? hintId : null].filter(Boolean).join(' ')

  return (
    <div className={styles.field}>
      <label className={styles.label} htmlFor={id}>
        {label}
        {optional && <span className={styles.optional}> · optional</span>}
      </label>
      {children({ id, describedBy: describedBy || undefined, invalid: Boolean(error) })}
      {hint && !error && (
        <span className={styles.hint} id={hintId}>
          {hint}
        </span>
      )}
      {error && (
        <span className={styles.error} id={errorId} role="alert">
          {error}
        </span>
      )}
    </div>
  )
}

interface TextFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id'> {
  label: string
  hint?: string
  error?: string
  optional?: boolean
  prefix?: string
  suffix?: string
}

export function TextField({
  label,
  hint,
  error,
  optional,
  prefix,
  suffix,
  className,
  ...rest
}: TextFieldProps) {
  return (
    <FieldShell label={label} hint={hint} error={error} optional={optional}>
      {({ id, describedBy, invalid }) => {
        const input = (
          <input
            {...rest}
            id={id}
            aria-describedby={describedBy}
            aria-invalid={invalid || undefined}
            className={`${styles.control} ${invalid ? styles.invalid : ''} ${className ?? ''}`}
          />
        )
        if (!prefix && !suffix) return input
        return (
          <div className={styles.prefixed}>
            {prefix && <span className={styles.prefix}>{prefix}</span>}
            {input}
            {suffix && <span className={styles.suffix}>{suffix}</span>}
          </div>
        )
      }}
    </FieldShell>
  )
}

interface PasswordFieldProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'id' | 'type'> {
  label: string
  hint?: string
  error?: string
}

/**
 * A password box with a reveal toggle, for checking what you actually typed.
 *
 * The visibility is deliberately per-field and resets on unmount: it is for
 * confirming a value in the moment, not a preference to be remembered.
 */
export function PasswordField({ label, hint, error, className, ...rest }: PasswordFieldProps) {
  const [visible, setVisible] = useState(false)

  return (
    <FieldShell label={label} hint={hint} error={error}>
      {({ id, describedBy, invalid }) => (
        <div className={styles.revealWrap}>
          <input
            {...rest}
            type={visible ? 'text' : 'password'}
            id={id}
            aria-describedby={describedBy}
            aria-invalid={invalid || undefined}
            className={`${styles.control} ${styles.revealInput} ${invalid ? styles.invalid : ''} ${className ?? ''}`}
          />
          <button
            type="button"
            className={styles.reveal}
            onClick={() => setVisible((current) => !current)}
            aria-controls={id}
            aria-pressed={visible}
            // The visible word alone ("Show") doesn't say show what, which is
            // all a screen reader would otherwise announce.
            aria-label={visible ? 'Hide password' : 'Show password'}
          >
            {visible ? 'Hide' : 'Show'}
          </button>
        </div>
      )}
    </FieldShell>
  )
}

interface SelectFieldProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, 'id'> {
  label: string
  hint?: string
  error?: string
  optional?: boolean
  children: ReactNode
}

export function SelectField({
  label,
  hint,
  error,
  optional,
  children,
  className,
  ...rest
}: SelectFieldProps) {
  return (
    <FieldShell label={label} hint={hint} error={error} optional={optional}>
      {({ id, describedBy, invalid }) => (
        <select
          {...rest}
          id={id}
          aria-describedby={describedBy}
          aria-invalid={invalid || undefined}
          className={`${styles.control} ${invalid ? styles.invalid : ''} ${className ?? ''}`}
        >
          {children}
        </select>
      )}
    </FieldShell>
  )
}

interface TextAreaFieldProps extends Omit<TextareaHTMLAttributes<HTMLTextAreaElement>, 'id'> {
  label: string
  hint?: string
  error?: string
  optional?: boolean
}

export function TextAreaField({
  label,
  hint,
  error,
  optional,
  className,
  ...rest
}: TextAreaFieldProps) {
  return (
    <FieldShell label={label} hint={hint} error={error} optional={optional}>
      {({ id, describedBy, invalid }) => (
        <textarea
          {...rest}
          id={id}
          aria-describedby={describedBy}
          aria-invalid={invalid || undefined}
          className={`${styles.control} ${invalid ? styles.invalid : ''} ${className ?? ''}`}
        />
      )}
    </FieldShell>
  )
}
