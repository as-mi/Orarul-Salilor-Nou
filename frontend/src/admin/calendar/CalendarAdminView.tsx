import { useEffect, useId, useState, type FormEvent, type KeyboardEvent } from 'react'
import { ApiError, api, useApi } from '../../lib/http'
import { AdminPage, Buton, Camp, INPUT, Mesaj, SeIncarca } from '../ui'
import { useDepartamente } from '../../lib/departamente'
import { CATEGORII, CULORI_PROPUSE, azi, culoareEveniment, lunaCurenta, rezumatPublicuri, type Categorie, type Banner, type Eveniment, type Luna, type TipLoc } from '../../calendar/api'
import { NavLuna } from '../../calendar/CalendarView'
import { UploadIcon } from '../../components/icons'
import { Fereastra } from '../../calendar/Fereastra'
import { DetaliiEveniment, GrilaLuna } from '../../calendar/GrilaLuna'
import { AlegeSala, CinePoateVedea, type Public } from '../rezervari'

type Optiuni = {
  categorii: Record<Categorie, string>
  ani: { valoare: string; eticheta: string }[]
  specializari: { valoare: string; eticheta: string }[]
  roluri: { valoare: string; eticheta: string }[]
  sali: { id: number; nume: string }[]
}

type FelLoc = TipLoc | 'nimic'


type Forma = {
  id: number | null
  titlu: string
  descriere: string
  categorie: Categorie
  toata_ziua: boolean
  zi_inceput: string
  ora_inceput: string
  zi_sfarsit: string
  ora_sfarsit: string
  felLoc: FelLoc
  loc: string
  link_loc: string
  link: string
  id_sala: string
  public: boolean
  publicuri: Public[]
  fara_sfarsit: boolean
  banner: Banner | null
  /* '' = culoarea categoriei */
  culoare: string
  repeta_anual: boolean
}

const goala = (zi: string): Forma => ({
  id: null, titlu: '', descriere: '', categorie: 'activitate', toata_ziua: false,
  zi_inceput: zi, ora_inceput: '18:00', zi_sfarsit: zi, ora_sfarsit: '20:00',
  felLoc: 'nimic', loc: '', link_loc: '', link: '', id_sala: '', public: true, publicuri: [],
  fara_sfarsit: false, banner: null, culoare: '', repeta_anual: false,
})

const dinEveniment = (e: Eveniment): Forma => ({
  id: Number(e.id), titlu: e.titlu, descriere: e.descriere ?? '', categorie: e.categorie, toata_ziua: e.toata_ziua,
  /* o apariție anuală se modifică în evenimentul original (datele lui, nu ale aparitiei) */
  zi_inceput: (e.inceput_original ?? e.inceput).slice(0, 10), ora_inceput: (e.inceput_original ?? e.inceput).slice(11, 16),
  zi_sfarsit: (e.sfarsit_original ?? e.sfarsit).slice(0, 10), ora_sfarsit: (e.sfarsit_original ?? e.sfarsit).slice(11, 16),
  felLoc: e.sala ? 'sala' : (e.tip_loc ?? (e.loc ? 'extern' : 'nimic')), loc: e.loc ?? '', link_loc: e.link_loc ?? '',
  link: e.link ?? '', id_sala: e.sala ? String(e.sala.id) : '',
  public: e.public, publicuri: e.publicuri.map(({ tip, valoare }) => ({ tip, valoare })),
  fara_sfarsit: !!e.fara_sfarsit, banner: e.banner ?? null, culoare: e.culoare ?? '', repeta_anual: !!e.repeta_anual,
})

/* zile între două date „AAAA-LL-ZZ” și o dată mutată cu n zile (la prânz UTC: fără surprize la ora de vară) */
const zileIntre = (a: string, b: string) => Math.round((Date.parse(`${b}T12:00Z`) - Date.parse(`${a}T12:00Z`)) / 86_400_000)
const plusZile = (zi: string, n: number) => new Date(Date.parse(`${zi}T12:00Z`) + n * 86_400_000).toISOString().slice(0, 10)
const dataScurta = (zi: string) =>
  new Date(`${zi}T12:00`).toLocaleDateString('ro-RO', { day: 'numeric', month: 'short', year: 'numeric' })

/* Completarea din titlu: totul de la evenimentul ales (descriere, categorie, ore, loc, sală, link,
   cine îl vede), mutat pe ziua aleasă acum, cu aceeași durată în zile. */
const dinSugestie = (e: Eveniment, zi: string): Forma => {
  const v = dinEveniment(e)
  return { ...v, id: null, zi_inceput: zi, zi_sfarsit: plusZile(zi, zileIntre(v.zi_inceput, v.zi_sfarsit)) }
}

/* „3 zile · 10:00–18:00” / „toată ziua” / „18:00–20:00” */
function durata(e: Eveniment): string {
  const zile = zileIntre(e.inceput.slice(0, 10), e.sfarsit.slice(0, 10)) + 1
  const ore = e.toata_ziua ? 'toată ziua' : e.fara_sfarsit ? `de la ${e.inceput.slice(11, 16)}` : `${e.inceput.slice(11, 16)}–${e.sfarsit.slice(11, 16)}`
  return zile > 1 ? `${zile} zile · ${ore}` : ore
}

/* Titlul, cu sugestii din evenimentele de până acum (ca în Google Calendar): scrii „Smarth…”,
   alegi „SmartHack 2026” și formularul se completează. Săgeți, Enter, Escape. */
function TitluCuSugestii({ valoare, onScrie, onAlege, cuSugestii }: {
  valoare: string
  onScrie: (v: string) => void
  onAlege: (e: Eveniment) => void
  cuSugestii: boolean
}) {
  const id = useId()
  const departamente = useDepartamente()
  const [sugestii, setSugestii] = useState<Eveniment[]>([])
  const [deschis, setDeschis] = useState(false)
  const [activ, setActiv] = useState(-1)

  useEffect(() => {
    const q = valoare.trim()
    if (!cuSugestii || !deschis || q.length < 2) {
      setSugestii([])
      return
    }
    let anulat = false
    const t = window.setTimeout(() => {
      api
        .get<Eveniment[]>(`/api/admin/calendar/sugestii?q=${encodeURIComponent(q)}`)
        .then((d) => {
          if (anulat) return
          setSugestii(d)
          setActiv(-1)
        })
        .catch(() => !anulat && setSugestii([]))
    }, 180)
    return () => {
      anulat = true
      window.clearTimeout(t)
    }
  }, [valoare, cuSugestii, deschis])

  const arata = deschis && sugestii.length > 0
  const alege = (e: Eveniment) => {
    setDeschis(false)
    setSugestii([])
    onAlege(e)
  }
  const taste = (ev: KeyboardEvent<HTMLInputElement>) => {
    if (!arata) return
    if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
      ev.preventDefault()
      const n = sugestii.length
      setActiv((a) => (ev.key === 'ArrowDown' ? (a + 1) % n : (a - 1 + n) % n))
    } else if (ev.key === 'Enter' && activ >= 0) {
      ev.preventDefault()
      alege(sugestii[activ])
    } else if (ev.key === 'Escape') {
      ev.preventDefault()
      ev.stopPropagation()
      setDeschis(false)
    }
  }

  return (
    <div className="relative">
      <input
        className={INPUT}
        value={valoare}
        onChange={(e) => {
          onScrie(e.target.value)
          setDeschis(true)
        }}
        onKeyDown={taste}
        onBlur={() => setDeschis(false)}
        required
        maxLength={160}
        autoFocus
        autoComplete="off"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={arata}
        aria-controls={`${id}-sugestii`}
        aria-activedescendant={arata && activ >= 0 ? `${id}-${activ}` : undefined}
        placeholder={cuSugestii ? 'scrie titlul; îți propun evenimentele de până acum' : undefined}
      />
      {arata && (
        <ul id={`${id}-sugestii`} role="listbox" aria-label="Evenimente de până acum" className="pixel-frame absolute left-0 right-0 top-full z-40 mt-2 max-h-80 overflow-y-auto bg-surface p-1">
          {sugestii.map((e, i) => (
            <li
              key={e.id}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === activ}
              // mousedown, nu click: altfel inputul pierde focusul și lista se închide înainte
              onMouseDown={(ev) => {
                ev.preventDefault()
                alege(e)
              }}
              onMouseEnter={() => setActiv(i)}
              className={`flex cursor-pointer gap-3 px-3 py-2 ${i === activ ? 'bg-surface-2' : ''}`}
            >
              <span aria-hidden="true" className="mt-1.5 h-2.5 w-2.5 shrink-0" style={{ background: culoareEveniment(e) }} />
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold text-ink">{e.titlu}</span>
                <span className="block text-xs text-ink-muted">
                  {dataScurta(e.inceput.slice(0, 10))} · {durata(e)}
                  {(e.sala?.nume ?? e.loc) && ` · ${e.sala?.nume ?? e.loc}`}
                </span>
                <span className="block truncate text-xs text-ink-muted">
                  {e.public ? 'toată lumea' : rezumatPublicuri(e.publicuri, departamente) || 'doar anumite grupuri'}
                </span>
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/* Bannerul: o imagine arătată în locul titlului, în fereastra evenimentului. */
function AlegeBanner({ banner, onBanner }: { banner: Banner | null; onBanner: (b: Banner | null) => void }) {
  const [lucreaza, setLucreaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const incarca = async (fisier: File | undefined) => {
    if (!fisier) return
    setLucreaza(true)
    setEroare(null)
    try {
      const d = new FormData()
      d.append('fisier', fisier)
      onBanner(await api.form<Banner>('/api/admin/calendar/banner', d))
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setLucreaza(false)
    }
  }
  const alegeFisier = (
    <label className="pixel-frame pixel-press inline-flex min-h-11 cursor-pointer items-center gap-2 bg-surface-2 px-3 text-sm text-ink hover:text-accent focus-within:[--px-c:var(--color-gold)]">
      <UploadIcon className="h-4 w-4" />
      {lucreaza ? 'Se încarcă…' : banner ? 'Schimbă' : 'Încarcă un banner'}
      <input
        type="file"
        accept="image/png,image/jpeg,image/webp,image/gif"
        className="sr-only"
        disabled={lucreaza}
        onChange={(e) => {
          void incarca(e.target.files?.[0])
          e.target.value = ''
        }}
      />
    </label>
  )
  return (
    <div className="space-y-2">
      <span className="block text-xs font-semibold text-ink">Banner (opțional)</span>
      {banner ? (
        <div className="space-y-2">
          <img src={banner.url} alt="Bannerul evenimentului" className="max-h-40 w-full bg-canvas object-contain object-left" />
          <div className="flex flex-wrap gap-2">
            {alegeFisier}
            <Buton varianta="pericol" onClick={() => onBanner(null)}>
              Scoate bannerul
            </Buton>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center gap-3">
          {alegeFisier}
          <span className="text-xs text-ink-muted">apare în locul titlului · PNG, JPEG, WebP sau GIF, cel mult 3 MB</span>
        </div>
      )}
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
    </div>
  )
}

const FELURI_LOC: [FelLoc, string, string][] = [
  ['sala', 'Sală a facultății', 'o rezervă în orar'],
  ['online', 'Online', 'cu link de intrare'],
  ['extern', 'Altă locație', 'cu adresă și hartă'],
  ['nimic', 'Nespecificat', 'se anunță ulterior'],
]

/* Panoul „Calendar ASMI”: grila lunii cu toate evenimentele (și cele private); click pe o zi
   adaugă un eveniment, click pe un eveniment îl deschide pentru modificare. */
export function CalendarAdminView() {
  const [luna, setLuna] = useState(lunaCurenta())
  const { data, eroare, reincarca } = useApi<Luna>(`/api/calendar?luna=${luna}`)
  const optiuni = useApi<Optiuni>('/api/admin/calendar/optiuni')
  const [forma, setForma] = useState<Forma | null>(null)
  const [rezervare, setRezervare] = useState<Eveniment | null>(null)

  return (
    <AdminPage
      lat
      titlu="Calendar ASMI"
      descriere="Evenimentele pentru toată lumea le vede oricine; pentru celelalte alegi grupurile: studenții (pe ani și specializări), voluntarii, CDDD… Un eveniment se poate ține într-o sală a facultății (pe care o rezervă), online sau în altă locație, și poate avea un link cu mai multe detalii."
    >
      <NavLuna
        luna={luna}
        onLuna={setLuna}
        extra={
          <Buton varianta="primar" onClick={() => setForma(goala(luna === lunaCurenta() ? azi() : `${luna}-01`))}>
            + Eveniment nou
          </Buton>
        }
      />
      {(eroare || optiuni.eroare) && <Mesaj ton="eroare">{eroare ?? optiuni.eroare}</Mesaj>}
      {!data ? <SeIncarca /> : <GrilaLuna luna={data} onZi={(zi) => setForma(goala(zi))} onEveniment={(e) => (e.rezervare || e.structura ? setRezervare(e) : setForma(dinEveniment(e)))} />}

      <Fereastra lata titlu={forma?.id ? 'Modifică evenimentul' : 'Eveniment nou'} deschisa={forma !== null} onInchide={() => setForma(null)}>
        {forma && !optiuni.data && <SeIncarca />}
        {forma && optiuni.data && (
          <FormularEveniment
            key={forma.id ?? `nou-${forma.zi_inceput}`}
            initiala={forma}
            o={optiuni.data}
            onGata={() => {
              setForma(null)
              reincarca()
            }}
          />
        )}
      </Fereastra>
      <Fereastra titlu={rezervare?.titlu ?? ''} deschisa={rezervare !== null} onInchide={() => setRezervare(null)}>
        {rezervare && (
          <DetaliiEveniment
            e={rezervare}
            actiuni={
              <p className="text-xs text-ink-muted">
                {rezervare.structura
                  ? 'Vine din structura anului universitar: o modifici din panoul „Structura anului”.'
                  : 'E o rezervare de sală: o modifici din panoul „Săli și rezervări”.'}
              </p>
            }
          />
        )}
      </Fereastra>
    </AdminPage>
  )
}

/* Formularul din panou, deschis din calendarul public de cine are permisiunea `evenimente` (CDDD):
   „Adaugă eveniment” (`zi`: un eveniment nou în ziua aleasă) sau „Modifică evenimentul”
   (`eveniment`). Opțiunile se cer doar când se deschide. */
export function EditorEveniment({ zi, eveniment, onInchide, onSalvat }: {
  zi?: string | null
  eveniment?: Eveniment | null
  onInchide: () => void
  onSalvat: () => void
}) {
  const deschis = !!eveniment || !!zi
  const optiuni = useApi<Optiuni>(deschis ? '/api/admin/calendar/optiuni' : null)
  return (
    <Fereastra lata titlu={eveniment ? 'Modifică evenimentul' : 'Eveniment nou'} deschisa={deschis} onInchide={onInchide}>
      {deschis && optiuni.eroare && <Mesaj ton="eroare">{optiuni.eroare}</Mesaj>}
      {deschis && !optiuni.data && !optiuni.eroare && <SeIncarca />}
      {deschis && optiuni.data && (
        <FormularEveniment
          key={eveniment ? `e-${eveniment.id}` : `nou-${zi}`}
          initiala={eveniment ? dinEveniment(eveniment) : goala(zi as string)}
          o={optiuni.data}
          onGata={onSalvat}
        />
      )}
    </Fereastra>
  )
}

/* Culoarea evenimentului: a categoriei (implicit), una din cele propuse sau oricare (selectorul nativ). */
function AlegeCuloare({ culoare, categorie, onCuloare }: { culoare: string; categorie: Categorie; onCuloare: (c: string) => void }) {
  const patrat = 'pixel-frame-flat inline-flex h-11 w-11 items-center justify-center sm:h-9 sm:w-9'
  const ales = (da: boolean) => (da ? 'outline outline-[3px] outline-offset-2 outline-ink' : '')
  const alta = culoare !== '' && !CULORI_PROPUSE.includes(culoare)
  return (
    <fieldset>
      <legend className="mb-1.5 text-sm text-ink-muted">Culoare</legend>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => onCuloare('')}
          aria-pressed={culoare === ''}
          className={`pixel-frame-flat inline-flex min-h-11 items-center gap-2 px-3 text-sm text-ink sm:min-h-9 ${ales(culoare === '')}`}
        >
          <span aria-hidden="true" className="h-3 w-3" style={{ background: CATEGORII[categorie].culoare }} />
          a categoriei
        </button>
        {CULORI_PROPUSE.map((c) => (
          <button
            key={c}
            type="button"
            onClick={() => onCuloare(c)}
            aria-pressed={culoare === c}
            aria-label={`Culoarea ${c}`}
            className={`${patrat} ${ales(culoare === c)}`}
            style={{ background: c }}
          />
        ))}
        <label className={`${patrat} relative cursor-pointer bg-surface-2 text-lg text-ink ${ales(alta)}`} style={alta ? { background: culoare } : undefined} title="Altă culoare">
          <span aria-hidden="true">{alta ? '' : '+'}</span>
          <input
            type="color"
            aria-label="Altă culoare"
            className="absolute inset-0 h-full w-full cursor-pointer opacity-0"
            value={culoare || '#38bdf8'}
            onChange={(e) => onCuloare(e.target.value)}
          />
        </label>
      </div>
    </fieldset>
  )
}

function FormularEveniment({ initiala, o, onGata }: { initiala: Forma; o: Optiuni; onGata: () => void }) {
  const [f, setF] = useState(initiala)
  const [eroare, setEroare] = useState<string | null>(null)
  const [conflict, setConflict] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState(false)
  // evenimentul după care s-a completat formularul (din sugestiile titlului)
  const [sursa, setSursa] = useState<Eveniment | null>(null)
  const set = <K extends keyof Forma>(k: K, v: Forma[K]) => setF((x) => ({ ...x, [k]: v }))

  // doar ora de început: nu are sens la „toată ziua”
  const fara = f.fara_sfarsit && !f.toata_ziua

  const trimite = async (forteaza = false) => {
    setLucreaza(true)
    setEroare(null)
    const body = {
      titlu: f.titlu,
      descriere: f.descriere || null,
      categorie: f.categorie,
      toata_ziua: f.toata_ziua,
      inceput: `${f.zi_inceput}T${f.toata_ziua ? '00:00' : f.ora_inceput}`,
      sfarsit: fara ? `${f.zi_inceput}T${f.ora_inceput}` : `${f.zi_sfarsit}T${f.toata_ziua ? '23:59' : f.ora_sfarsit}`,
      fara_sfarsit: fara,
      id_banner: f.banner?.id ?? null,
      culoare: f.culoare || null,
      repeta_anual: f.repeta_anual,
      tip_loc: f.felLoc === 'nimic' ? null : f.felLoc,
      loc: f.felLoc === 'online' || f.felLoc === 'extern' ? f.loc || null : null,
      link_loc: f.felLoc === 'online' || f.felLoc === 'extern' ? f.link_loc || null : null,
      link: f.link || null,
      id_sala: f.felLoc === 'sala' && f.id_sala ? Number(f.id_sala) : null,
      public: f.public,
      publicuri: f.public ? [] : f.publicuri,
      forteaza,
    }
    try {
      if (f.id) await api.put(`/api/admin/calendar/${f.id}`, body)
      else await api.post('/api/admin/calendar', body)
      onGata()
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setConflict(e.message)
      else setEroare((e as Error).message)
    } finally {
      setLucreaza(false)
    }
  }

  const sterge = async () => {
    if (!f.id || !window.confirm(`Ștergi „${f.titlu}”? Rezervarea sălii (dacă are) dispare și ea.`)) return
    try {
      await api.del(`/api/admin/calendar/${f.id}`)
      onGata()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    void trimite()
  }

  const grilaDoua = 'grid grid-cols-1 gap-3 sm:grid-cols-2'
  const radio = 'h-4 w-4 accent-[var(--color-accent)]'

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <Camp eticheta="Titlu">
        <TitluCuSugestii
          valoare={f.titlu}
          onScrie={(v) => set('titlu', v)}
          cuSugestii={f.id === null}
          onAlege={(e) => {
            setF((x) => dinSugestie(e, x.zi_inceput))
            setSursa(e)
            setConflict(null)
          }}
        />
      </Camp>
      {sursa && (
        <Mesaj ton="info">
          Completat după „{sursa.titlu}” din {dataScurta(sursa.inceput.slice(0, 10))}: descrierea, orele, durata, locul și cine îl
          vede, pe ziua aleasă. Verifică și schimbă ce e diferit anul acesta.
        </Mesaj>
      )}
      <AlegeBanner banner={f.banner} onBanner={(b) => set('banner', b)} />

      <div className={grilaDoua}>
        <Camp eticheta="Categorie">
          <select className={INPUT} value={f.categorie} onChange={(e) => set('categorie', e.target.value as Categorie)}>
            {Object.entries(CATEGORII).filter(([k]) => k !== 'rezervare' && k !== 'academic').map(([k, c]) => (
              <option key={k} value={k}>
                {c.titlu}
              </option>
            ))}
          </select>
        </Camp>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 self-end pb-3 text-sm text-ink">
          <label className="flex items-center gap-2">
            <input type="checkbox" className={radio} checked={f.toata_ziua} onChange={(e) => set('toata_ziua', e.target.checked)} />
            Toată ziua
          </label>
          {!f.toata_ziua && (
            <label className="flex items-center gap-2">
              <input type="checkbox" className={radio} checked={f.fara_sfarsit} onChange={(e) => set('fara_sfarsit', e.target.checked)} />
              Fără oră de final
            </label>
          )}
          <label className="flex items-center gap-2" title={f.felLoc === 'sala' ? 'Un eveniment cu sală rezervată nu se poate repeta' : undefined}>
            <input
              type="checkbox"
              className={radio}
              checked={f.repeta_anual}
              disabled={f.felLoc === 'sala'}
              onChange={(e) => set('repeta_anual', e.target.checked)}
            />
            Se repetă în fiecare an
          </label>
        </div>
      </div>

      <AlegeCuloare culoare={f.culoare} categorie={f.categorie} onCuloare={(c) => set('culoare', c)} />

      <div className={grilaDoua}>
        <div className="grid grid-cols-[1fr_auto] gap-2">
          <Camp eticheta="Începe">
            <input
              type="date"
              className={INPUT}
              value={f.zi_inceput}
              required
              onChange={(e) => {
                const v = e.target.value
                setF((x) => ({ ...x, zi_inceput: v, zi_sfarsit: x.zi_sfarsit < v ? v : x.zi_sfarsit }))
              }}
            />
          </Camp>
          {!f.toata_ziua && (
            <Camp eticheta="Ora">
              <input type="time" step={900} className={INPUT} value={f.ora_inceput} required onChange={(e) => set('ora_inceput', e.target.value)} />
            </Camp>
          )}
        </div>
        {!fara && (
          <div className="grid grid-cols-[1fr_auto] gap-2">
            <Camp eticheta="Se termină">
              <input type="date" className={INPUT} value={f.zi_sfarsit} min={f.zi_inceput} required onChange={(e) => set('zi_sfarsit', e.target.value)} />
            </Camp>
            {!f.toata_ziua && (
              <Camp eticheta="Ora">
                <input type="time" step={900} className={INPUT} value={f.ora_sfarsit} required onChange={(e) => set('ora_sfarsit', e.target.value)} />
              </Camp>
            )}
          </div>
        )}
      </div>

      <fieldset className="space-y-3">
        <legend className="mb-1.5 text-xs font-semibold text-ink">Unde</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4" role="radiogroup" aria-label="Unde are loc">
          {FELURI_LOC.map(([v, t, d]) => (
            <label
              key={v}
              className={`flex cursor-pointer flex-col gap-0.5 p-2.5 text-left ${
                f.felLoc === v ? 'pixel-frame-flat bg-surface-2 [--px-c:var(--color-accent)]' : 'bg-canvas text-ink-muted hover:text-ink'
              }`}
            >
              <span className="flex items-center gap-2 text-sm font-semibold text-ink">
                <input type="radio" name="fel-loc" className={radio} checked={f.felLoc === v} onChange={() => set('felLoc', v)} />
                {t}
              </span>
              <span className="text-xs">{d}</span>
            </label>
          ))}
        </div>
        {f.felLoc === 'sala' && (
          <>
            <AlegeSala
              id={f.id_sala}
              nume={o.sali.find((s) => String(s.id) === f.id_sala)?.nume ?? null}
              cerere={
                f.zi_inceput === f.zi_sfarsit && (f.toata_ziua || f.ora_inceput < f.ora_sfarsit)
                  ? { data: f.zi_inceput, ora_inceput: f.toata_ziua ? '00:00' : f.ora_inceput, ora_sfarsit: f.toata_ziua ? '23:59' : f.ora_sfarsit }
                  : null
              }
              onAlege={(id) => set('id_sala', id)}
            />
            {f.zi_inceput !== f.zi_sfarsit && <p className="text-xs text-coral">O sală se poate rezerva doar pentru un eveniment de o singură zi.</p>}
          </>
        )}
        {f.felLoc === 'online' && (
          <div className={grilaDoua}>
            <Camp eticheta="Platforma (opțional)">
              <input className={INPUT} value={f.loc} onChange={(e) => set('loc', e.target.value)} placeholder="Google Meet, Zoom, Discord…" maxLength={160} />
            </Camp>
            <Camp eticheta="Link de intrare">
              <input type="url" inputMode="url" className={INPUT} value={f.link_loc} onChange={(e) => set('link_loc', e.target.value)} placeholder="https://meet.google.com/…" maxLength={500} />
            </Camp>
          </div>
        )}
        {f.felLoc === 'extern' && (
          <div className={grilaDoua}>
            <Camp eticheta="Adresa sau numele locului">
              <input className={INPUT} value={f.loc} onChange={(e) => set('loc', e.target.value)} placeholder="ex. Bowling Mall Vitan, Calea Vitan 55" maxLength={160} required />
            </Camp>
            <Camp eticheta="Link spre hartă (opțional)">
              <input type="url" inputMode="url" className={INPUT} value={f.link_loc} onChange={(e) => set('link_loc', e.target.value)} placeholder="https://maps.app.goo.gl/…" maxLength={500} />
            </Camp>
            {!f.link_loc && f.loc.trim() && <p className="text-xs text-ink-muted sm:col-span-2">Fără link, studenții primesc o căutare pe Google Maps după adresă.</p>}
          </div>
        )}
      </fieldset>

      <Camp eticheta="Link cu mai multe detalii (opțional)">
        <input
          type="url"
          inputMode="url"
          className={INPUT}
          value={f.link}
          onChange={(e) => set('link', e.target.value)}
          placeholder="formular de înscriere, postare, pagina evenimentului…"
          maxLength={500}
        />
      </Camp>

      <Camp eticheta="Descriere">
        <textarea className={`${INPUT} min-h-24`} value={f.descriere} onChange={(e) => set('descriere', e.target.value)} maxLength={4000} />
      </Camp>

      <fieldset className="space-y-3">
        <legend className="mb-1.5 text-xs font-semibold text-ink">Cine îl vede</legend>
        <CinePoateVedea
          nume="vizibil-eveniment"
          ce="evenimentul"
          public={f.public}
          publicuri={f.publicuri}
          onPublic={(v) => set('public', v)}
          onPublicuri={(p) => set('publicuri', p)}
          o={o}
        />
      </fieldset>

      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {conflict && (
        <Mesaj ton="avertisment">
          {conflict}
          <div className="mt-2">
            <Buton varianta="pericol" onClick={() => void trimite(true)} disabled={lucreaza}>
              Salvează oricum
            </Buton>
          </div>
        </Mesaj>
      )}

      <div className="flex flex-col-reverse gap-3 border-t-[3px] border-line pt-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          {f.id && (
            <Buton varianta="pericol" onClick={() => void sterge()}>
              Șterge
            </Buton>
          )}
        </div>
        <Buton
          type="submit"
          varianta="primar"
          disabled={lucreaza || (!f.public && f.publicuri.length === 0) || (f.felLoc === 'sala' && !f.id_sala) || (f.felLoc === 'extern' && !f.loc.trim())}
          className="sm:min-w-48"
        >
          {f.id ? 'Salvează' : 'Adaugă evenimentul'}
        </Buton>
      </div>
    </form>
  )
}
