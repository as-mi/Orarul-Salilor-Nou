import { useEffect, useRef, useState } from 'react'
import type { UserInfo } from '../lib/api'
import { Sidebar } from './Sidebar'
import { TopBar } from './TopBar'
import { Landing } from './Landing'
import { useRuta } from '../lib/ruta'
import { OrarView } from '../orar/OrarView'
import { SaliView } from '../orar/SaliView'
import { GrupeView } from '../orar/GrupeView'
import { ProfesoriView } from '../orar/ProfesoriView'
import { OrarulMeuView } from '../orar/OrarulMeuView'
import { CalendarView } from '../calendar/CalendarView'
import { CalendarAdminView } from '../admin/calendar/CalendarAdminView'
import { SaliAdminView } from '../admin/sali/SaliAdminView'
import { LibereView } from '../orar/LibereView'
import { TutoriateView } from '../orar/TutoriateView'
import { PoliticiView } from './PoliticiView'
import type { Tab } from '../orar/Cautare'
import { Footer } from './Footer'
import { ADMIN_NAV, AdminPanel, AdminTabs, deschise, navPentru, type AdminView } from './AdminPanel'
import { AdminOverview } from './AdminOverview'
import { AdminUsers } from './AdminUsers'
import { SesizariView } from '../admin/sesizari/SesizariView'
import { InterfataView } from '../admin/interfata/InterfataView'
import { iesiDinPrevizualizare, useInterfata } from '../lib/interfata'
import { stratTema } from './tema/Tema'
import { IncarcareView } from '../admin/incarcare/IncarcareView'
import { CitireWebView } from '../admin/citire/CitireWebView'
import { SchemaView } from '../admin/schema/SchemaView'
import { StructuraView } from '../admin/structura/StructuraView'
import { GeneratorView } from '../admin/generator/GeneratorView'

const COLLAPSED_KEY = 'orar:sidebar:collapsed'

function loadCollapsed(): boolean {
  try {
    return localStorage.getItem(COLLAPSED_KEY) === '1'
  } catch {
    return false
  }
}

export function Shell({ user, loading }: { user: UserInfo | null; loading: boolean }) {
  const [collapsed, setCollapsed] = useState(loadCollapsed)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [adminOpen, setAdminOpen] = useState(false)
  const [adminView, setAdminView] = useState<AdminView>('overview')
  // cât e deschis panoul admin, sidebar-ul pornește strâns, dar poate fi extins;
  // alegerea de aici nu atinge preferința salvată
  const [adminCollapsed, setAdminCollapsed] = useState(true)

  const nav = navPentru(user)
  const tema = useInterfata()
  const fundal = stratTema(tema.fundal, 'fundal')
  // secțiunea aleasă trebuie să fie printre cele permise (de ex. după un rol retras)
  const permise = deschise(nav)
  const view: AdminView = permise.some((n) => n.id === adminView) ? adminView : (permise[0]?.id ?? 'overview')
  const mainCollapsed = adminOpen ? adminCollapsed : collapsed
  const ruta = useRuta()
  const main = useRef<HTMLElement>(null)
  const TITLURI = { acasa: 'Prima pagină', grupe: 'Grupe', grupa: 'Orarul grupei', sala: 'Orarul sălii', profesor: 'Orarul profesorului', profesori: 'Profesori', sali: 'Săli', libere: 'Săli libere', 'orarul-meu': 'Orarul meu', calendar: 'Calendar ASMI', tutoriate: 'Tutoriate', confidentialitate: 'Confidențialitate', cookies: 'Cookies', 'date-personale': 'Date personale' }
  const titlu = adminOpen ? (ADMIN_NAV.find((n) => n.id === view)?.label ?? 'Panou admin') : TITLURI[ruta.pagina]
  useEffect(() => {
    document.title = `${titlu} · Orarul Sălilor`
  }, [titlu])

  // la schimbarea paginii: închide panoul admin și meniul mobil, urcă la începutul paginii
  useEffect(() => {
    setAdminOpen(false)
    setMobileOpen(false)
    main.current?.scrollTo(0, 0)
  }, [ruta.url])

  const pagina = () => {
    const s = ruta.slug
    switch (ruta.pagina) {
      case 'grupa':
      case 'sala':
      case 'profesor':
        return s ? <OrarView key={ruta.url} context={ruta.pagina} slug={s} semigrupa={ruta.params.get('sg')} logat={!!user} /> : <Landing />
      case 'grupe':
        return <GrupeView />
      case 'profesori':
        return <ProfesoriView />
      case 'calendar':
        return <CalendarView params={ruta.params} logat={!!user} />
      case 'orarul-meu':
        return <OrarulMeuView user={user} loading={loading} />
      case 'sali':
        return <SaliView />
      case 'libere':
        return <LibereView params={ruta.params} />
      case 'tutoriate':
        return <TutoriateView />
      case 'confidentialitate':
      case 'cookies':
      case 'date-personale':
        return <PoliticiView politica={ruta.pagina} />
      default:
        return <Landing tab={(ruta.params.get('tab') as Tab | null) ?? undefined} />
    }
  }

  // Escape închide meniul mobil
  useEffect(() => {
    if (!mobileOpen) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobileOpen(false)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [mobileOpen])

  const toggleAdmin = () => {
    setAdminOpen((a) => !a)
    setAdminCollapsed(true)
    setMobileOpen(false)
  }

  const toggleCollapsed = () => {
    if (adminOpen) {
      setAdminCollapsed((c) => !c)
      return
    }
    setCollapsed((c) => {
      const next = !c
      try {
        localStorage.setItem(COLLAPSED_KEY, next ? '1' : '0')
      } catch {
        /* ignoră */
      }
      return next
    })
  }

  return (
    <div className="flex h-dvh overflow-hidden bg-canvas text-ink">
      <a
        href="#continut"
        onClick={(e) => {
          // mutăm doar focusul, fără să adăugăm #continut în URL
          e.preventDefault()
          main.current?.focus()
        }}
        className="hud sr-only bg-gold px-3 py-2 text-void focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[60]"
      >
        Sari la conținut
      </a>
      <Sidebar
        user={user}
        ruta={adminOpen ? null : ruta.pagina}
        collapsed={mainCollapsed}
        adminOpen={adminOpen}
        onToggle={toggleCollapsed}
        onToggleAdmin={toggleAdmin}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />
      {adminOpen && (
        <AdminPanel
          nav={nav}
          view={view}
          onSelectView={setAdminView}
          onClose={() => setAdminOpen(false)}
        />
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar user={user} loading={loading} onMenu={() => setMobileOpen(true)} />
        {tema.previzualizare && (
          <div role="status" className="flex shrink-0 flex-wrap items-center justify-between gap-2 bg-gold px-4 py-2 text-sm text-void">
            <span>
              Previzualizare: <strong>{tema.previzualizare.nume}</strong> — doar tu o vezi; nu e publicată.
            </span>
            <button type="button" onClick={iesiDinPrevizualizare} className="min-h-11 font-semibold underline">
              Ieși din previzualizare
            </button>
          </div>
        )}
        {adminOpen && (
          <AdminTabs
            nav={nav}
            view={view}
            onSelectView={setAdminView}
            onClose={() => setAdminOpen(false)}
          />
        )}
        <main
          ref={main}
          id="continut"
          tabIndex={-1}
          className={`flex-1 overflow-y-auto focus:outline-none ${fundal ? fundal.className : 'pixel-sky'}`}
          style={fundal?.style}
        >
          <div className="flex min-h-full flex-col">
            <div className="flex-1">
              {adminOpen ? (
                {
                  overview: <AdminOverview onNavigate={setAdminView} vizibile={permise.map((n) => n.id)} />,
                  incarcare: <IncarcareView />,
                  citire: <CitireWebView />,
                  structura: <StructuraView />,
                  generator: <GeneratorView />,
                  sali: <SaliAdminView />,
                  calendar: <CalendarAdminView />,
                  schema: <SchemaView />,
                  users: <AdminUsers />,
                  sesizari: <SesizariView />,
                  interfata: <InterfataView onPrevizualizare={() => setAdminOpen(false)} />,
                }[view]
              ) : (
                pagina()
              )}
            </div>
            <Footer />
          </div>
        </main>
      </div>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-void/80 md:hidden"
          aria-hidden="true"
          onClick={() => setMobileOpen(false)}
        />
      )}
    </div>
  )
}
