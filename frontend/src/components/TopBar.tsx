import type { UserInfo } from '../lib/api'
import { CautareGlobala } from './CautareGlobala'
import { LogOutIcon, MenuIcon } from './icons'

export function TopBar({ user, loading, onMenu }: { user: UserInfo | null; loading: boolean; onMenu: () => void }) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b-[3px] border-line bg-surface px-4">
      <button
        type="button"
        onClick={onMenu}
        className="-ml-2 flex h-11 w-11 shrink-0 items-center justify-center text-ink-muted hover:text-gold md:hidden"
        aria-label="Deschide meniul"
      >
        <MenuIcon className="h-4 w-4" />
      </button>

      <div className="min-w-0 flex-1">
        <CautareGlobala logat={!!user} />
      </div>

      {loading ? (
        <span role="status" className="font-mono text-sm text-ink-muted">
          se încarcă<span className="cursor-blink text-gold">_</span>
        </span>
      ) : user ? (
        <a
          href="/auth/logout"
          className="pixel-frame pixel-press flex min-h-9 shrink-0 items-center gap-2 bg-surface-2 px-3 py-1.5 text-xs font-medium text-ink-muted hover:text-gold hover:[--px-c:var(--color-gold)]"
        >
          <LogOutIcon className="h-4 w-4" />
          <span className="sr-only sm:not-sr-only">Deconectează-te</span>
        </a>
      ) : (
        <a
          href="/auth/login"
          className="hud pixel-frame pixel-press shrink-0 bg-accent px-3 py-2 text-void [--px-c:var(--color-accent-strong)] hover:bg-gold hover:[--px-c:var(--color-ink)]"
        >
          <span className="sm:hidden">Conectează-te</span>
          <span className="hidden sm:inline">Conectează-te · Cont ASMI</span>
        </a>
      )}
    </header>
  )
}
