import { useEffect, useRef, type ReactNode } from 'react'
import { CloseIcon } from '../components/icons'

/* Fereastră modală peste <dialog> nativ: focusul rămâne înăuntru, Escape o închide,
   click pe fundal la fel. */
export function Fereastra({ titlu, deschisa, onInchide, children, lata }: {
  titlu: ReactNode
  deschisa: boolean
  onInchide: () => void
  children: ReactNode
  lata?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current
    if (!d) return
    if (deschisa && !d.open) d.showModal()
    if (!deschisa && d.open) d.close()
  }, [deschisa])

  return (
    <dialog
      ref={ref}
      onClose={onInchide}
      onClick={(e) => e.target === ref.current && onInchide()}
      className={`pixel-frame m-auto w-[calc(100%-2rem)] bg-surface p-0 text-ink backdrop:bg-void/70 ${lata ? 'max-w-2xl' : 'max-w-lg'}`}
    >
      {deschisa && (
        <div className="max-h-[85vh] overflow-y-auto p-5">
          <div className="mb-4 flex items-start justify-between gap-3">
            <h2 className="pixel-title text-2xl leading-tight text-ink">{titlu}</h2>
            <button
              type="button"
              onClick={onInchide}
              className="-mr-2 -mt-1 flex h-11 w-11 shrink-0 items-center justify-center text-ink-muted hover:text-accent"
              aria-label="Închide"
            >
              <CloseIcon className="h-4 w-4" />
            </button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  )
}
