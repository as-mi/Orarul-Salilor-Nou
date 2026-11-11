import type { UserInfo } from '../lib/api'
import { LogOutIcon, MenuIcon } from './icons'

export function TopBar({
  user,
  loading,
  onMenu,
}: {
  user: UserInfo | null
  loading: boolean
  onMenu: () => void
}) {
  return (
    <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-canvas/80 px-4 backdrop-blur">
      <button
        type="button"
        onClick={onMenu}
        className="rounded-md p-1.5 text-ink-muted hover:text-ink md:hidden"
        aria-label="Deschide meniul"
      >
        <MenuIcon className="h-5 w-5" />
      </button>

      <div className="min-w-0 flex-1">
        <div className="truncate text-sm font-semibold text-ink">Prima pagină</div>
        <div className="font-mono text-[0.79rem] text-ink-muted">~/orarul-salilor</div>
      </div>

      <div className="flex items-center gap-3">
        {loading ? (
          <span className="font-mono text-xs text-ink-muted">se încarcă…</span>
        ) : user ? (
          <div className="flex items-center gap-3">
            <div className="hidden text-right sm:block">
              <div className="text-xs font-medium text-ink">{user.nume}</div>
              <div className="font-mono text-[0.72rem] text-ink-muted">{user.email}</div>
            </div>
            {user.roluri.realm.length > 0 && (
              <span className="hidden items-center gap-1 rounded-full bg-navy px-2.5 py-1 font-mono text-[0.72rem] text-accent ring-1 ring-accent/30 md:flex">
                {user.roluri.realm.slice(0, 3).join(' · ')}
              </span>
            )}
            <a
              href="/auth/logout"
              className="flex items-center gap-1.5 rounded-md border border-line px-3 py-1.5 text-xs font-medium text-ink-muted hover:border-accent/40 hover:text-accent"
            >
              <LogOutIcon className="h-4 w-4" />
              <span className="hidden sm:inline">Deconectează-te</span>
            </a>
          </div>
        ) : (
          <a
            href="/auth/login"
            className="rounded-md bg-accent px-4 py-2 text-xs font-semibold text-canvas shadow-[0_0_18px_rgba(63,176,228,0.35)] transition hover:bg-accent-strong"
          >
            Conectează-te · Cont ASMI
          </a>
        )}
      </div>
    </header>
  )
}
