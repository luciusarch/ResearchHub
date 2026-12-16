import { Eye, EyeOff, LoaderCircle, type LucideIcon } from 'lucide-react'
import { useState, type ComponentProps, type ReactNode } from 'react'
import { tr } from '../../i18n/tr'

type Variant = 'primary' | 'secondary' | 'outline' | 'ghost' | 'destructive'

export function buttonClass(variant: Variant = 'primary') {
  return `button button--${variant}`
}

type ButtonProps = ComponentProps<'button'> & { variant?: Variant; pending?: boolean }

export function Button({ variant = 'primary', pending = false, disabled, className, children, type = 'button',
  ...props }: ButtonProps) {
  return (
    <button {...props} type={type} disabled={disabled || pending} aria-busy={pending || undefined}
      className={`${buttonClass(variant)}${className ? ` ${className}` : ''}`}>
      {pending && <LoaderCircle size={17} className="spinner" aria-hidden="true" />}
      {children}
    </button>
  )
}

export function IconButton({ icon: Icon, label, ...props }: Omit<ButtonProps, 'children' | 'aria-label'> & {
  icon: LucideIcon; label: string
}) {
  return <Button variant="ghost" {...props} className={`icon-button ${props.className ?? ''}`}
    aria-label={label} title={label}><Icon size={19} aria-hidden="true" /></Button>
}

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input {...props} className={`input${className ? ` ${className}` : ''}`} />
}

export function Select({ className, ...props }: ComponentProps<'select'>) {
  return <select {...props} className={`input select${className ? ` ${className}` : ''}`} />
}

export function PasswordInput(props: Omit<ComponentProps<'input'>, 'type'>) {
  const [visible, setVisible] = useState(false)
  return (
    <div className="password-input">
      <Input {...props} type={visible ? 'text' : 'password'} />
      <IconButton icon={visible ? EyeOff : Eye} label={visible ? tr.hidePassword : tr.showPassword}
        aria-controls={props.id} onClick={() => setVisible(!visible)} />
    </div>
  )
}

export function FormField({ id, label, error, children }: { id: string; label: string; error?: string; children: ReactNode }) {
  return <div className="form-field">
    <label htmlFor={id}>{label}</label>
    {children}
    {error && <p id={`${id}-error`} className="field-error">{error}</p>}
  </div>
}
