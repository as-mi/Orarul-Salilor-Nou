import { useEffect, useMemo, useState } from 'react'
import { api, useApi } from '../lib/http'
import { Buton, Mesaj, SeIncarca } from '../components/ui'
import { ZILE_AFISARE, type Activitate, type Optiuni, type Orar, type OrarulMeu } from './api'
import { CampuriGrupa, useAlegereGrupa } from './Cautare'
import { cheie } from './Personalizare'

/* „Orarul meu” personalizat pe cont (vezi backend/app/public/orar_meu.py):
   - modul „Elimină ore”: fiecare oră are un „−” — orele grupei se scot (și se pot repune din
     „Ore scoase”), cele adăugate din alte grupe se șterg;
   - „Adaugă ore de la altă grupă”: alegi orice grupă (alt domeniu, an, serie) și adaugi ore din
     orarul ei. Sunt legături: urmează orarul oficial al acelei grupe; cele care nu se mai găsesc
     apar într-un avertisment. */

const ORDINE_ZILE = Object.keys(ZILE_AFISARE)
const ordine = (x: Activitate, y: Activitate) =>
  ORDINE_ZILE.indexOf(x.zi) - ORDINE_ZILE.indexOf(y.zi) || x.inceput.localeCompare(y.inceput)
const descriere = (a: Activitate) =>
  `${a.materie}${a.tip ? ` ${a.tip}` : ''} · ${ZILE_AFISARE[a.zi] ?? a.zi} ${a.inceput}–${a.sfarsit}`

/* Eticheta din colțul orelor adăugate („din 242”) și a tutoriatelor ținute de cont. */
export const etichetaAdaugata = (a: Activitate) =>
  a.adaugata ? [`din ${a.adaugata.sursa.replace(/^Grupa /, '')}`] : a.tinut ? ['îl ții tu'] : []

export function useEditareMeu(
  orar: OrarulMeu | null,
  setOrar: (o: OrarulMeu) => void,
  ascunse: Set<string>,
  setAscunse: (s: Set<string>) => void,
) {
  const [editez, setEditez] = useState(false)
  const [ultima, setUltima] = useState<Activitate | null>(null) // ultima oră scoasă: „anulează” / „toată materia”
  const [eroare, setEroare] = useState<string | null>(null)

  const trimite = (p: Promise<OrarulMeu>) =>
    p
      .then((o) => {
        setOrar(o)
        setEroare(null)
      })
      .catch((e: Error) => setEroare(e.message))

  const repune = (chei: string[]) => {
    setAscunse(new Set([...ascunse].filter((k) => !chei.includes(k))))
    setUltima(null)
  }
  const scoate = (a: Activitate) => {
    if (a.adaugata) {
      void trimite(api.del<OrarulMeu>(`/api/eu/orar/adaugate/${a.adaugata.id}`))
      return
    }
    setAscunse(new Set([...ascunse, cheie(a)]))
    setUltima(a)
  }
  const scoateMateria = (materie: string) => {
    const chei = (orar?.activitati ?? []).filter((a) => !a.adaugata && a.materie === materie).map(cheie)
    setAscunse(new Set([...ascunse, ...chei]))
    setUltima(null)
  }
  const adauga = (slug: string, k: string) => trimite(api.post<OrarulMeu>('/api/eu/orar/adaugate', { slug, cheie: k }))
  const sterge = (id: number) => trimite(api.del<OrarulMeu>(`/api/eu/orar/adaugate/${id}`))

  // tutoriatele ținute nu se scot din orar (vin din TUTOR)
  const actiune = (a: Activitate) => a.tinut ? null : (
    <button
      type="button"
      onClick={(e) => {
        e.stopPropagation()
        scoate(a)
      }}
      aria-label={`${a.adaugata ? 'Șterge' : 'Scoate'} ${descriere(a)}`}
      title={a.adaugata ? 'Șterge ora adăugată' : 'Scoate ora din orarul meu'}
      className="pixel-frame-flat grid h-8 w-8 place-items-center bg-canvas text-base font-bold leading-none text-coral [--px-c:var(--color-coral)] hover:bg-coral hover:text-void"
    >
      −
    </button>
  )

  return { editez, setEditez, ultima, eroare, repune, scoate, scoateMateria, adauga, sterge, actiune }
}

export type Editare = ReturnType<typeof useEditareMeu>

/* Bara de deasupra grilei: butoanele, avertismentul pentru orele dispărute, orele scoase și
   panoul de adăugare. */
/* Butoanele din „Personalizează”: modul „Elimină ore” și „Adaugă ore de la altă grupă”.
   `onAles`: pe telefon, panoul se strânge ca să se vadă orarul. */
export function ButoaneMeu({ ed, adaug, setAdaug, onAles }: {
  ed: Editare
  adaug: string | null
  setAdaug: (a: string | null) => void
  onAles: () => void
}) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap sm:gap-3">
      <Buton
        varianta={ed.editez ? 'primar' : 'secundar'}
        aria-pressed={ed.editez}
        onClick={() => {
          ed.setEditez(!ed.editez)
          onAles()
        }}
      >
        <span aria-hidden="true" className="text-base leading-none">{ed.editez ? '✓' : '−'}</span>
        {ed.editez ? 'Gata' : 'Elimină ore'}
      </Buton>
      <Buton
        aria-expanded={adaug !== null}
        onClick={() => {
          setAdaug(adaug === null ? '' : null)
          onAles()
        }}
      >
        <span aria-hidden="true" className="text-base leading-none">+</span>
        <span>
          Adaugă ore<span className="hidden sm:inline"> de la altă grupă</span>
        </span>
      </Buton>
    </div>
  )
}

/* Sub „Personalizează”: bara modului „Elimină ore”, avertismentele, orele scoase și panoul
   de adăugare. `adaug`: null = închis; '' = nicio grupă aleasă încă. */
export function PanouMeu({ ed, orar, ascunse, adaug, setAdaug }: {
  ed: Editare
  orar: OrarulMeu
  ascunse: Set<string>
  adaug: string | null
  setAdaug: (a: string | null) => void
}) {
  const scoase = useMemo(
    () => orar.activitati.filter((a) => !a.adaugata && a.pentru_tip !== 'tutoriat' && ascunse.has(cheie(a))).sort(ordine),
    [orar, ascunse],
  )
  const ultima = ed.ultima
  const maiMulte = ultima ? orar.activitati.filter((a) => !a.adaugata && a.materie === ultima.materie && !ascunse.has(cheie(a))).length : 0

  return (
    <div className="space-y-3 print:hidden">
      {ed.editez && (
        /* modul rămâne la vedere și cu „Personalizează” strâns: aici se iese din el */
        <div className="pixel-frame-flat flex items-center gap-3 bg-surface px-3 py-2 [--px-c:var(--color-coral)]">
          <p className="min-w-0 flex-1 text-sm text-ink">
            Apasă <span className="font-bold text-coral">−</span> pe o oră ca s-o scoți
            <span className="text-ink-muted">; orele adăugate (chenar punctat) se șterg.</span>
          </p>
          <Buton varianta="primar" onClick={() => ed.setEditez(false)} className="shrink-0">
            ✓ Gata
          </Buton>
        </div>
      )}
      {ed.eroare && <Mesaj ton="eroare">{ed.eroare}</Mesaj>}

      {orar.lipsa.length > 0 && (
        <Mesaj ton="avertisment">
          <div className="space-y-2">
            <p>
              {orar.lipsa.length === 1 ? 'O oră adăugată nu mai există' : `${orar.lipsa.length} ore adăugate nu mai există`} în
              orarul grupei de la care le-ai luat (s-au mutat sau orarul s-a schimbat):
            </p>
            <ul className="space-y-1">
              {orar.lipsa.map((x) => (
                <li key={x.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 text-ink">
                  <span>{x.eticheta}</span>
                  <button type="button" onClick={() => setAdaug(x.slug)} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
                    caută din nou
                  </button>
                  <button type="button" onClick={() => void ed.sterge(x.id)} className="text-coral underline decoration-dotted underline-offset-4 hover:text-gold">
                    scoate
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </Mesaj>
      )}

      {ultima && maiMulte > 0 && (
        <p role="status" className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-ink-muted">
          <span>
            Ai scos <span className="text-ink">{descriere(ultima)}</span>.
          </span>
          <button type="button" onClick={() => ed.scoateMateria(ultima.materie)} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
            scoate toate orele de {ultima.materie} ({maiMulte})
          </button>
          <button type="button" onClick={() => ed.repune([cheie(ultima)])} className="text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
            anulează
          </button>
        </p>
      )}

      {ed.editez && scoase.length > 0 && (
        <section className="pixel-frame-flat bg-surface p-3">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <h2 className="hud text-xs text-ink-muted">Ore scoase · {scoase.length}</h2>
            <button type="button" onClick={() => ed.repune(scoase.map(cheie))} className="text-xs text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
              repune toate
            </button>
          </div>
          <ul className="flex flex-wrap gap-2">
            {scoase.map((a) => (
              <li key={cheie(a)} className="flex items-center gap-2 bg-canvas px-2 py-1 text-sm text-ink">
                <span>{descriere(a)}</span>
                <button type="button" onClick={() => ed.repune([cheie(a)])} className="text-xs text-accent hover:text-gold">
                  repune
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {adaug !== null && <AdaugaOre key={adaug} initiala={adaug} orar={orar} ed={ed} onInchide={() => setAdaug(null)} />}
    </div>
  )
}

function AdaugaOre({ initiala, orar, ed, onInchide }: { initiala: string; orar: OrarulMeu; ed: Editare; onInchide: () => void }) {
  const { data, eroare } = useApi<Optiuni>('/api/orar/optiuni')
  return (
    <section aria-label="Adaugă ore de la altă grupă" className="pixel-frame space-y-4 bg-surface p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base text-ink">Adaugă ore de la altă grupă</h2>
          <p className="text-xs text-ink-muted">
            Din orice grupă, serie sau an. Orele adăugate urmează orarul acelei grupe: dacă se schimbă sala sau
            profesorul, se schimbă și la tine.
          </p>
        </div>
        <button type="button" onClick={onInchide} className="text-sm text-ink-muted hover:text-gold" aria-label="Închide">
          ×
        </button>
      </div>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? <SeIncarca /> : <AlegeSiAdauga o={data} initiala={initiala} orar={orar} ed={ed} />}
    </section>
  )
}

function AlegeSiAdauga({ o, initiala, orar, ed }: { o: Optiuni; initiala: string; orar: OrarulMeu; ed: Editare }) {
  const a = useAlegereGrupa(o)
  const { setGrupa } = a
  useEffect(() => {
    if (initiala) setGrupa(initiala)
  }, [initiala, setGrupa])
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <CampuriGrupa a={a} />
      </div>
      {a.grupa && <OreleGrupei slug={a.grupa} orar={orar} ed={ed} />}
    </>
  )
}

function OreleGrupei({ slug, orar, ed }: { slug: string; orar: OrarulMeu; ed: Editare }) {
  const { data, eroare } = useApi<Orar>(`/api/orar/grupa/${encodeURIComponent(slug)}`)
  const [lucreaza, setLucreaza] = useState<string | null>(null)
  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!data) return <SeIncarca />
  const proprii = new Set(orar.activitati.filter((x) => !x.adaugata).map((x) => x.id))
  const adaugate = new Set(orar.activitati.filter((x) => x.adaugata).map((x) => x.id))
  const lista = data.activitati.filter((x) => x.pentru_tip !== 'tutoriat').sort(ordine)
  if (!lista.length) return <p className="text-sm text-ink-muted">{data.titlu} nu are ore în acest semestru.</p>
  return (
    <ul className="max-h-[28rem] space-y-1 overflow-y-auto pr-1">
      {lista.map((x) => {
        const k = cheie(x)
        const stare = proprii.has(x.id) ? 'deja în orarul tău' : adaugate.has(x.id) ? '✓ adăugată' : null
        return (
          <li key={`${x.id}|${k}`} className="flex flex-wrap items-center gap-x-4 gap-y-1 bg-canvas px-3 py-2 text-sm">
            <span className="w-32 shrink-0 font-mono text-ink-muted">
              {(ZILE_AFISARE[x.zi] ?? x.zi).slice(0, 3)} {x.inceput}–{x.sfarsit}
            </span>
            <span className="min-w-0 flex-1 text-ink">
              {x.materie}
              {x.tip && <span className="text-ink-muted"> {x.tip}</span>}
              <span className="text-ink-muted">
                {x.sala && ` · ${x.sala}`}
                {x.profesor && ` · ${x.profesor}`}
                {x.frecventa && ` · ${x.frecventa === 'SI' ? 'impar' : 'par'}`}
                {x.semigrupa && ` · ${x.semigrupa.replace('_', ' ')}`}
                {x.saptamani && ` · ${x.saptamani}`}
              </span>
            </span>
            {stare ? (
              <span className="text-xs text-grass">{stare}</span>
            ) : (
              <Buton
                disabled={lucreaza !== null}
                onClick={() => {
                  setLucreaza(k)
                  void ed.adauga(slug, k).finally(() => setLucreaza(null))
                }}
              >
                {lucreaza === k ? 'Se adaugă…' : 'Adaugă'}
              </Buton>
            )}
          </li>
        )
      })}
    </ul>
  )
}
