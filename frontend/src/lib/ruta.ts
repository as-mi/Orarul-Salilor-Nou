import { useEffect, useState } from 'react'

/* Rutare minimă prin History API, ca orarele să aibă linkuri directe:
   /                         prima pagină (opțional ?tab=grupe|sali|fereastra|profesori)
   /grupa/<slug>?sg=Gr_1     orarul unei grupe (cu semigrupa aleasă)
   /sala/<slug>              orarul unei săli
   /profesor/<slug>          orarul unui profesor
   /grupe                    toate grupele, pe specializări
   /profesori                toți profesorii, alfabetic
   /orarul-meu               orarul grupei salvate pe cont (doar conectat)
   /calendar?luna=2026-11    Calendarul ASMI
   /sali                     toate sălile, cu gradul de ocupare
   /libere?data=&de=&pana=   sălile libere într-o fereastră
   /tutoriate                tutoriatele semestrului, pe serii
   /tutoriate/aplica         înscrierea ca tutore (campania ASMI)
   /confidentialitate, /cookies, /date-personale   politicile din footer
   /panou-admin              panoul de admin (Overview); /panou-admin/<secțiune>, de ex. /panou-admin/interfata
   Serverul trebuie să răspundă cu index.html la orice astfel de cale (Vite o face deja). */

export type Pagina = 'acasa' | 'grupe' | 'grupa' | 'sala' | 'profesor' | 'profesori' | 'sali' | 'libere' | 'orarul-meu' | 'calendar' | 'tutoriate'
  | 'confidentialitate' | 'cookies' | 'date-personale' | 'panou-admin'

/** `url` = path + query; se schimbă la fiecare navigare (bun ca `key` / dependență de efect). */
export type Ruta = { pagina: Pagina; slug: string | null; params: URLSearchParams; url: string }

const PAGINI: Pagina[] = ['grupe', 'grupa', 'sala', 'profesor', 'profesori', 'sali', 'libere', 'orarul-meu', 'calendar', 'tutoriate', 'confidentialitate', 'cookies', 'date-personale', 'panou-admin']
const EVENIMENT = 'orar:ruta'

export function parseRuta(cale: string, query: string): Ruta {
  const [prim, slug] = cale.split('/').filter(Boolean).map(decodeURIComponent)
  const params = new URLSearchParams(query)
  const pagina = (PAGINI as string[]).includes(prim) ? (prim as Pagina) : 'acasa'
  return { pagina, slug: slug ?? null, params, url: cale + query }
}

export function linkRuta(pagina: Pagina, slug?: string | null, params?: Record<string, string | null | undefined>): string {
  const q = new URLSearchParams()
  Object.entries(params ?? {}).forEach(([k, v]) => v && q.set(k, v))
  const cale = pagina === 'acasa' ? '' : slug ? `${pagina}/${encodeURIComponent(slug)}` : pagina
  const s = q.toString()
  return `/${cale}${s ? `?${s}` : ''}`
}

export function navigheaza(href: string, { inlocuieste = false } = {}) {
  if (href === location.pathname + location.search) return
  if (inlocuieste) history.replaceState(null, '', href)
  else history.pushState(null, '', href)
  window.dispatchEvent(new Event(EVENIMENT))
}

/** Linkurile vechi (#/grupa/x) devin /grupa/x, ca bookmark-urile să meargă în continuare. */
function migreazaHash() {
  if (location.hash.startsWith('#/')) history.replaceState(null, '', location.hash.slice(1))
}

/** Click pe un <a> intern → navigare fără reîncărcarea paginii. */
function interceptClick(e: MouseEvent) {
  if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
  const a = (e.target as Element | null)?.closest?.('a')
  if (!a || (a.target && a.target !== '_self') || a.hasAttribute('download')) return
  const href = a.getAttribute('href')
  if (!href || href.startsWith('#')) return
  const url = new URL(a.href)
  if (url.origin !== location.origin || /^\/(api|auth)(\/|$)/.test(url.pathname)) return
  e.preventDefault()
  navigheaza(url.pathname + url.search)
}

const curenta = () => parseRuta(location.pathname, location.search)

export function useRuta(): Ruta {
  const [ruta, setRuta] = useState(() => {
    migreazaHash()
    return curenta()
  })
  useEffect(() => {
    const f = () => setRuta(curenta())
    window.addEventListener('popstate', f)
    window.addEventListener(EVENIMENT, f)
    document.addEventListener('click', interceptClick)
    return () => {
      window.removeEventListener('popstate', f)
      window.removeEventListener(EVENIMENT, f)
      document.removeEventListener('click', interceptClick)
    }
  }, [])
  return ruta
}
