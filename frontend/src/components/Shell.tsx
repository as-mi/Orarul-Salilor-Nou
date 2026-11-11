import { useState } from 'react'
import type { UserInfo } from '../lib/api'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import { Landing } from './Landing'
import { Footer } from './Footer'

export function Shell({ user, loading }: { user: UserInfo | null; loading: boolean }) {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden bg-canvas text-ink">
      <Sidebar
        user={user}
        collapsed={collapsed}
        onToggle={() => setCollapsed((c) => !c)}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar user={user} loading={loading} onMenu={() => setMobileOpen(true)} />
        <main className="flex-1 overflow-y-auto">
          <div className="flex min-h-full flex-col">
            <div className="flex-1">
              <Landing />
            </div>
            <Footer />
          </div>
        </main>
      </div>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 md:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}
    </div>
  )
}
