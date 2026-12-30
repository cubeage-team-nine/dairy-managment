import { useEffect, useId, useRef } from 'react'

function CommonModal({ isOpen, onClose, title, children }) {
  const dialogRef = useRef(null)
  const headingId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!isOpen || !dialog) return
    if (!dialog.open) dialog.showModal()
    return () => { if (dialog.open) dialog.close() }
  }, [isOpen])

  if (!isOpen) return null

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={headingId}
      className="fixed inset-0 m-auto max-h-[calc(100dvh-1.5rem)] w-[calc(100%-1.5rem)] max-w-lg overflow-hidden rounded-2xl border border-border bg-white p-0 text-foreground shadow-xl backdrop:bg-[#10251b]/60"
      onCancel={event => { event.preventDefault(); onClose() }}
      onClick={event => {
        if (event.target !== event.currentTarget) return
        const box = event.currentTarget.getBoundingClientRect()
        if (event.clientX < box.left || event.clientX > box.right ||
            event.clientY < box.top || event.clientY > box.bottom) onClose()
      }}
    >
      <div className="flex max-h-[calc(100dvh-1.5rem)] min-h-0 flex-col">
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-border bg-primary-soft px-4 py-3 sm:px-6">
          <h2 id={headingId} className="min-w-0 break-words text-lg font-bold">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Close" className="grid size-11 shrink-0 place-items-center rounded-lg text-foreground hover:bg-white">
            <span aria-hidden="true" className="text-xl leading-none">&times;</span>
          </button>
        </div>
        <div className="min-h-0 overflow-y-auto overscroll-contain px-4 py-4 sm:px-6">{children}</div>
      </div>
    </dialog>
  )
}

export default CommonModal
