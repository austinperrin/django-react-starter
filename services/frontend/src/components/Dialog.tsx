import { useEffect, useRef, type ReactNode } from 'react'

type Props = { labelledBy: string; onCancel: () => void; busy?: boolean; children: ReactNode }

export function Dialog({ labelledBy, onCancel, busy = false, children }: Props) {
  const ref = useRef<HTMLDialogElement>(null)

  useEffect(() => {
    const dialog = ref.current
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const previousOverflow = document.documentElement.style.overflow
    document.documentElement.style.overflow = 'hidden'
    if (dialog && !dialog.open) dialog.showModal()
    return () => {
      if (dialog?.open) dialog.close()
      document.documentElement.style.overflow = previousOverflow
      if (previous?.isConnected) previous.focus()
    }
  }, [])

  return <dialog ref={ref} aria-labelledby={labelledBy} onCancel={(event) => {
    event.preventDefault()
    if (!busy) onCancel()
  }}>{children}</dialog>
}
