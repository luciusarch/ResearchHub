import { useEffect, useRef, type ReactNode, type RefObject } from 'react'

export function Modal({ open, label, onClose, trigger, className, children }: {
  open: boolean
  label: string
  onClose: () => void
  trigger: RefObject<HTMLElement | null>
  className?: string
  children: ReactNode
}) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    if (!open || !dialog) return
    const previousOverflow = document.body.style.overflow
    dialog.showModal()
    document.body.style.overflow = 'hidden'
    return () => {
      dialog.close()
      document.body.style.overflow = previousOverflow
      trigger.current?.focus()
    }
  }, [open, trigger])

  return <dialog ref={ref} aria-label={label} className={className}
    onCancel={(event) => { event.preventDefault(); onClose() }}
    onClick={(event) => { if (event.target === event.currentTarget) onClose() }}>
    {children}
  </dialog>
}
