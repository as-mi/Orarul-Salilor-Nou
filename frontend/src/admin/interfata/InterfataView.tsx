import { useEffect, useMemo, useRef, useState, type DragEvent } from 'react'
import { api, ApiError, useApi } from '../api'
import { AdminPage, Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { previzualizeaza, reincarcaInterfata, ziLocala, type Miscare, type TemaPublica, type TemeZi, type Zona } from '../../lib/interfata'
import { ETICHETE_PREDEFINITE, type CheiePredefinita } from '../../components/tema/predefinite'
import { ScenaFooter, stratTema } from '../../components/tema/Tema'
import { ChevronIcon } from '../../components/icons'
import { reincarcaDepartamentele, type Departament } from '../../lib/departamente'

type Tema = Omit<TemaPublica, 'imagine' | 'id'> & {
  id: number
  activa: boolean
  de_la: string
  pana_la: string
  anual: boolean
  id_fisier: number | null
  creat_de: string
  actualizat_la: string
}

type Fisier = { id: number; nume: string; tip_mime: string; marime: number; latime: number; inaltime: number; url: string }

type Raspuns = { teme: Tema[]; fisiere: Fisier[]; predefinite: CheiePredefinita[] }

type Ciorna = Omit<Tema, 'id' | 'creat_de' | 'actualizat_la'> & { id: number | null }

const ZONE: Record<Zona, string> = { footer: 'Banda footerului', fundal: 'Fundalul paginilor' }
const MISCARI: Record<Miscare, string> = {
  traverseaza: 'Trece dintr-o parte în alta',
  model: 'Repetat ca un model (se deplasează încet)',
  balans: 'Se leagănă pe loc',
  static: 'Static',
}
const LUNI = ['ian', 'feb', 'mar', 'apr', 'mai', 'iun', 'iul', 'aug', 'sep', 'oct', 'noi', 'dec']
const CULORI = ['var(--color-gold)', 'var(--color-accent)', 'var(--color-coral)', 'var(--color-grass)', 'var(--color-accent-strong)']

/* Ce se potrivește, implicit, fiecărui desen. */
const IMPLICITE: Record<CheiePredefinita, Partial<Ciorna>> = {
  sanie: { zona: 'footer', miscare: 'traverseaza', directie: 'stanga', inaltime_px: 56, durata_s: 18, text: null },
  dubita: { zona: 'footer', miscare: 'traverseaza', directie: 'dreapta', inaltime_px: 56, durata_s: 18, text: 'CARAVANA EDU' },
  // 192 px pentru pătratul de 64: fulgi de 3 px, ca înainte
  zapada: { zona: 'fundal', miscare: 'model', inaltime_px: 192, durata_s: 16, text: null },
  valuri: { zona: 'footer', miscare: 'static', text: null },
  stele: { zona: 'fundal', miscare: 'static', text: null },
  frunze: { zona: 'fundal', miscare: 'model', directie: 'stanga', inaltime_px: 192, durata_s: 24, text: null },
  petale: { zona: 'fundal', miscare: 'model', directie: 'stanga', inaltime_px: 192, durata_s: 28, text: null },
  licurici: { zona: 'fundal', miscare: 'model', directie: 'stanga', inaltime_px: 192, durata_s: 48, text: null },
}

const azi = () => ziLocala()

const bisect = (a: number) => a % 4 === 0 && (a % 100 !== 0 || a % 400 === 0)

/* 29 februarie într-un an nebisect nu e o dată. Anual, anul nu contează: trecem la un an
   bisect. O singură dată: devine 28 februarie. */
function dataValida(iso: string, anual: boolean): string {
  let a = Number(iso.slice(0, 4))
  if (iso.slice(5) !== '02-29' || bisect(a)) return iso
  if (!anual) return `${a}-02-28`
  while (!bisect(a)) a++
  return `${a}-02-29`
}

function ciornaNoua(zona: Zona): Ciorna {
  const an = new Date().getFullYear()
  const cheie: CheiePredefinita = zona === 'footer' ? 'sanie' : 'zapada'
  return {
    id: null, nume: '', zona, activa: true, de_la: `${an}-12-01`, pana_la: `${an}-12-31`, anual: true,
    sursa: 'predefinit', cheie_predefinita: cheie, id_fisier: null, text: null, link: null, miscare: 'traverseaza',
    directie: 'stanga', durata_s: 18, inaltime_px: 56, estompare: 0, ...IMPLICITE[cheie],
  }
}

/* Tema-ciornă în forma pe care o desenează site-ul (cu adresa imaginii alese). */
function caPublica(c: Ciorna, fisiere: Fisier[]): TemaPublica {
  const f = fisiere.find((x) => x.id === c.id_fisier)
  return {
    id: c.id, nume: c.nume || 'Temă fără nume', zona: c.zona, sursa: c.sursa,
    cheie_predefinita: c.sursa === 'predefinit' ? c.cheie_predefinita : null,
    imagine: c.sursa === 'imagine' && f ? { url: f.url, latime: f.latime, inaltime: f.inaltime } : null,
    text: c.text, link: c.zona === 'footer' ? c.link : null, miscare: c.miscare, directie: c.directie, durata_s: c.durata_s, inaltime_px: c.inaltime_px,
    estompare: c.estompare,
  }
}

const ziLuna = (iso: string) => `${Number(iso.slice(8, 10))} ${LUNI[Number(iso.slice(5, 7)) - 1]}`
const perioada = (t: { de_la: string; pana_la: string; anual: boolean }) =>
  t.anual ? `${ziLuna(t.de_la)} → ${ziLuna(t.pana_la)}, în fiecare an` : `${t.de_la} → ${t.pana_la}`

/* „Customizează interfața”: teme pe perioade pentru fundalul paginilor și banda footerului. */
export function InterfataView({ onPrevizualizare }: { onPrevizualizare: () => void }) {
  const { data, eroare, reincarca } = useApi<Raspuns>('/api/admin/interfata')
  const [ciorna, setCiorna] = useState<Ciorna | null>(null)

  const salvat = () => {
    reincarca()
    reincarcaInterfata()
  }

  return (
    <AdminPage
      titlu="Customizează interfața"
      descriere="Fundalul paginilor și banda animată de deasupra footerului, pe perioade: sania lui Moș Crăciun de sărbători, dubița Caravanei EDU primăvara sau imaginile voastre. Când două teme se suprapun, se vede cea cu perioada mai scurtă."
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <>
          <PeData />
          <Cronologie teme={data.teme} />
          {ciorna ? (
            <Editor
              key={ciorna.id ?? 'noua'}
              initiala={ciorna}
              fisiere={data.fisiere}
              predefinite={data.predefinite}
              onGata={() => {
                setCiorna(null)
                salvat()
              }}
              onRenunta={() => setCiorna(null)}
              onPrevizualizare={onPrevizualizare}
            />
          ) : (
            <>
              <ListaTeme zona="fundal" teme={data.teme} onEditeaza={setCiorna} onNoua={() => setCiorna(ciornaNoua('fundal'))} onSchimbat={salvat} />
              <ListaTeme zona="footer" teme={data.teme} onEditeaza={setCiorna} onNoua={() => setCiorna(ciornaNoua('footer'))} onSchimbat={salvat} />
            </>
          )}
          <Departamente />
          <Imagini fisiere={data.fisiere} onSchimbat={reincarca} />
        </>
      )}
    </AdminPage>
  )
}

/* Ce vede un vizitator într-o zi aleasă (aceeași rezolvare ca site-ul). */
function PeData() {
  const [zi, setZi] = useState(azi())
  const { data } = useApi<TemeZi & { data: string }>(zi ? `/api/admin/interfata/calendar?data=${zi}` : null)
  return (
    <Sectiune titlu="Ce se vede pe data…">
      <div className="flex flex-wrap items-end gap-4">
        <Camp eticheta="Data">
          <input type="date" className={INPUT} value={zi} onChange={(e) => setZi(e.target.value)} />
        </Camp>
        {zi && data && (
          <p className="text-sm text-ink-muted">
            Footer: <span className="text-ink">{data.footer?.nume ?? 'valurile (implicit)'}</span> · Fundal:{' '}
            <span className="text-ink">{data.fundal?.nume ?? 'cerul cu stele (implicit)'}</span>
          </p>
        )}
      </div>
      {zi && data && <Previzualizare fundal={data.fundal} footer={data.footer} />}
    </Sectiune>
  )
}

/* O miniatură a site-ului: fundalul, un card de conținut și banda footerului. */
function Previzualizare({ fundal, footer }: { fundal: TemaPublica | null; footer: TemaPublica | null }) {
  const strat = stratTema(fundal, 'fundal')
  return (
    <div className="pixel-frame-flat mt-4 overflow-hidden" aria-label="Previzualizare">
      <div className={`h-40 p-4 ${strat ? strat.className : 'pixel-sky'}`} style={strat?.style}>
        <div className="pixel-frame max-w-xs bg-surface p-3 text-sm text-ink">
          <div className="hud text-gold">Orarul grupei</div>
          Așa arată conținutul peste fundal.
        </div>
      </div>
      <div className="bg-canvas">
        <ScenaFooter tema={footer} />
        <div className="border-t-[3px] border-line px-4 py-3 text-xs text-ink-muted">footer</div>
      </div>
    </div>
  )
}

/* Anul pe două benzi (footer, fundal), cu perioadele temelor; suprapunerile se văd. */
function Cronologie({ teme }: { teme: Tema[] }) {
  const zi = (iso: string) => (Date.UTC(2001, Number(iso.slice(5, 7)) - 1, Number(iso.slice(8, 10))) - Date.UTC(2001, 0, 1)) / 86_400_000
  const segmente = (t: Tema): [number, number][] => {
    if (!t.anual) {
      const an = String(new Date().getFullYear())
      if (t.pana_la.slice(0, 4) < an || t.de_la.slice(0, 4) > an) return []
      const a = t.de_la.slice(0, 4) < an ? 0 : zi(t.de_la)
      const b = t.pana_la.slice(0, 4) > an ? 364 : zi(t.pana_la)
      return [[a, b]]
    }
    const a = zi(t.de_la)
    const b = zi(t.pana_la)
    return a <= b ? [[a, b]] : [[a, 364], [0, b]]
  }
  const acum = zi(azi())
  return (
    <Sectiune titlu="Anul pe scurt">
      <div className="space-y-3">
        {(Object.keys(ZONE) as Zona[]).map((z) => {
          const aleZonei = teme.filter((t) => t.zona === z)
          return (
            <div key={z}>
              <div className="mb-1 text-xs text-ink-muted">{ZONE[z]}</div>
              <div className="relative bg-surface-2" style={{ height: Math.max(1, aleZonei.length) * 14 + 6 }}>
                {aleZonei.map((t, i) =>
                  segmente(t).map(([a, b], j) => (
                    <div
                      key={`${t.id}-${j}`}
                      title={`${t.nume}: ${perioada(t)}`}
                      className="absolute h-3"
                      style={{
                        left: `${(a / 365) * 100}%`,
                        width: `${(Math.max(1, b - a + 1) / 365) * 100}%`,
                        top: 3 + i * 14,
                        background: CULORI[t.id % CULORI.length],
                        opacity: t.activa ? 1 : 0.3,
                      }}
                    />
                  )),
                )}
                <div className="absolute inset-y-0 w-0.5 bg-ink" style={{ left: `${(acum / 365) * 100}%` }} title="azi" />
              </div>
            </div>
          )
        })}
        <div className="@container grid grid-cols-12 text-center text-xs text-ink-muted">
          {LUNI.map((l) => (
            <span key={l} title={l}>
              <span className="@md:hidden">{l[0].toUpperCase()}</span>
              <span className="hidden @md:inline">{l}</span>
            </span>
          ))}
        </div>
      </div>
    </Sectiune>
  )
}

const corpTema = (t: Tema): Omit<Ciorna, 'id'> => {
  const { id: _id, creat_de: _c, actualizat_la: _a, ...rest } = t
  return rest
}

/* Temele unei zone: fundalurile paginilor sau banda footerului. */
function ListaTeme({ zona, teme: toate, onEditeaza, onNoua, onSchimbat }: {
  zona: Zona
  teme: Tema[]
  onEditeaza: (c: Ciorna) => void
  onNoua: () => void
  onSchimbat: () => void
}) {
  const [lucreaza, setLucreaza] = useState<number | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const teme = toate.filter((t) => t.zona === zona)

  const [info, setInfo] = useState<string | null>(null)
  /* frunze toamna, ninsoare iarna, petale primăvara, licurici vara; ce există deja rămâne cum e */
  async function anotimpuri() {
    setLucreaza(-1)
    setEroare(null)
    setInfo(null)
    try {
      const { adaugate } = await api.post<{ adaugate: Tema[] }>('/api/admin/interfata/anotimpuri')
      setInfo(
        adaugate.length
          ? `Am adăugat: ${adaugate.map((t) => t.nume).join(', ')}.`
          : 'Fiecare anotimp are deja fundalul lui.',
      )
      onSchimbat()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-au putut adăuga.')
    } finally {
      setLucreaza(null)
    }
  }

  async function actiune(t: Tema, fa: () => Promise<unknown>) {
    setLucreaza(t.id)
    setEroare(null)
    try {
      await fa()
      onSchimbat()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-a putut salva.')
    } finally {
      setLucreaza(null)
    }
  }

  return (
    <Sectiune
      titlu={zona === 'fundal' ? 'Fundaluri' : 'Footer'}
      actiuni={
        <div className="flex flex-wrap gap-2">
          {zona === 'fundal' && (
            <Buton disabled={lucreaza !== null} onClick={() => void anotimpuri()}>
              Fundalurile anotimpurilor
            </Buton>
          )}
          <Buton varianta="primar" onClick={onNoua}>{zona === 'fundal' ? '+ Fundal nou' : '+ Footer nou'}</Buton>
        </div>
      }
    >
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {info && <Mesaj ton="info">{info}</Mesaj>}
      {teme.length === 0 ? (
        <p className="text-sm text-ink-muted">
          {zona === 'fundal' ? 'Niciun fundal încă: site-ul arată cerul cu stele.' : 'Niciun footer încă: site-ul arată valurile.'}
        </p>
      ) : (
        <ul className="@container space-y-3">
          {teme.map((t) => (
            <li key={t.id} className="flex flex-col gap-3 bg-surface-2 px-3 py-3 @2xl:flex-row @2xl:items-center">
              <div className="flex min-w-0 flex-1 items-start gap-3">
                <span className="mt-1.5 h-3 w-3 shrink-0" style={{ background: CULORI[t.id % CULORI.length] }} aria-hidden="true" />
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-semibold text-ink">
                    <span>{t.nume}</span>
                    {t.anual && <span className="whitespace-nowrap"><Insigna>se repetă anual</Insigna></span>}
                    {!t.activa && <span className="whitespace-nowrap"><Insigna ton="avertisment">oprită</Insigna></span>}
                  </div>
                  <div className="text-xs leading-relaxed text-ink-muted">
                    {perioada(t)} ·{' '}
                    {t.sursa === 'predefinit' && t.cheie_predefinita ? ETICHETE_PREDEFINITE[t.cheie_predefinita] : 'imagine încărcată'}
                    {t.link && <> · duce la <span className="break-all text-ink">{t.link.replace(/^https?:\/\//, '')}</span></>}
                  </div>
                </div>
              </div>
              <div className="grid grid-cols-[auto_1fr_1fr] items-center gap-2 @2xl:flex">
                <label className="mr-2 flex min-h-11 items-center gap-2 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={t.activa}
                    disabled={lucreaza === t.id}
                    onChange={(e) => actiune(t, () => api.put(`/api/admin/interfata/${t.id}`, { ...corpTema(t), activa: e.target.checked }))}
                  />
                  activă
                </label>
                <Buton disabled={lucreaza === t.id} onClick={() => onEditeaza({ ...corpTema(t), id: t.id })}>Editează</Buton>
                <Buton
                  varianta="pericol"
                  disabled={lucreaza === t.id}
                  onClick={() => window.confirm(`Ștergi tema „${t.nume}”?`) && actiune(t, () => api.del(`/api/admin/interfata/${t.id}`))}
                >
                  Șterge
                </Buton>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Sectiune>
  )
}

function Editor({ initiala, fisiere, predefinite, onGata, onRenunta, onPrevizualizare }: {
  initiala: Ciorna
  fisiere: Fisier[]
  predefinite: CheiePredefinita[]
  onGata: () => void
  onRenunta: () => void
  onPrevizualizare: () => void
}) {
  const [c, setC] = useState<Ciorna>(initiala)
  const [salveaza, setSalveaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const pune = (p: Partial<Ciorna>) => setC((v) => ({ ...v, ...p }))
  const publica = useMemo(() => caPublica(c, fisiere), [c, fisiere])

  async function trimite() {
    setSalveaza(true)
    setEroare(null)
    const { id, ...rest } = c
    const corp = { ...rest, de_la: dataValida(c.de_la, c.anual), pana_la: dataValida(c.pana_la, c.anual) }
    try {
      if (id === null) await api.post('/api/admin/interfata', corp)
      else await api.put(`/api/admin/interfata/${id}`, corp)
      onGata()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-a putut salva.')
    } finally {
      setSalveaza(false)
    }
  }

  const numar = (camp: 'durata_s' | 'inaltime_px' | 'estompare', min: number, max: number) => (
    <input
      type="number"
      className={INPUT}
      min={min}
      max={max}
      value={c[camp]}
      onChange={(e) => pune({ [camp]: Math.min(max, Math.max(min, Number(e.target.value) || min)) })}
    />
  )

  return (
    <Sectiune titlu={c.id === null ? 'Temă nouă' : `Editezi „${initiala.nume}”`}>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-4">
          <Camp eticheta="Nume">
            <input className={INPUT} maxLength={80} value={c.nume} onChange={(e) => pune({ nume: e.target.value })} placeholder="de ex.: Sania lui Moș Crăciun" />
          </Camp>
          <div className="grid gap-4 sm:grid-cols-2">
            <Camp eticheta="Unde">
              <select className={INPUT} value={c.zona} onChange={(e) => pune({ zona: e.target.value as Zona })}>
                {(Object.keys(ZONE) as Zona[]).map((z) => <option key={z} value={z}>{ZONE[z]}</option>)}
              </select>
            </Camp>
            <Camp eticheta="Ce arată">
              <select
                className={INPUT}
                value={c.sursa}
                onChange={(e) => {
                  const sursa = e.target.value as Ciorna['sursa']
                  // înapoi la desene: un desen ales, altfel formularul ar arăta unul și ar trimite niciunul
                  pune(sursa === 'predefinit' ? { sursa, cheie_predefinita: c.cheie_predefinita ?? predefinite[0] ?? 'sanie' } : { sursa })
                }}
              >
                <option value="predefinit">Un desen din aplicație</option>
                <option value="imagine">O imagine încărcată</option>
              </select>
            </Camp>
          </div>
          {c.sursa === 'predefinit' ? (
            <Camp eticheta="Desenul">
              <select
                className={INPUT}
                value={c.cheie_predefinita ?? ''}
                onChange={(e) => {
                  const k = e.target.value as CheiePredefinita
                  pune({ cheie_predefinita: k, ...IMPLICITE[k], nume: c.nume || ETICHETE_PREDEFINITE[k] })
                }}
              >
                {predefinite.map((k) => <option key={k} value={k}>{ETICHETE_PREDEFINITE[k]}</option>)}
              </select>
            </Camp>
          ) : (
            <Camp eticheta="Imaginea" ajutor="Le încarci mai jos, în „Imagini”.">
              <select className={INPUT} value={c.id_fisier ?? ''} onChange={(e) => pune({ id_fisier: e.target.value ? Number(e.target.value) : null })}>
                <option value="">— alege —</option>
                {fisiere.map((f) => <option key={f.id} value={f.id}>{f.nume} ({f.latime}×{f.inaltime})</option>)}
              </select>
            </Camp>
          )}
          {c.sursa === 'predefinit' && c.cheie_predefinita === 'dubita' && (
            <Camp eticheta="Textul de pe dubiță" ajutor="Litere, cifre, spațiu, ! - . (diacriticele devin litera simplă).">
              <input className={INPUT} maxLength={40} value={c.text ?? ''} onChange={(e) => pune({ text: e.target.value })} />
            </Camp>
          )}
          {c.zona === 'footer' && (
            <Camp eticheta="Link (opțional)" ajutor="Un click pe bandă deschide adresa într-o filă nouă, de ex. sania → cid.galantom.ro.">
              <input
                className={INPUT}
                type="url"
                inputMode="url"
                maxLength={300}
                placeholder="https://cid.galantom.ro"
                value={c.link ?? ''}
                onChange={(e) => pune({ link: e.target.value || null })}
              />
            </Camp>
          )}
          <div>
            <span className="mb-1.5 block text-xs font-semibold text-ink">Perioada</span>
            <div className="flex flex-wrap gap-2" role="group" aria-label="Cât de des">
              <Buton varianta={c.anual ? 'primar' : 'secundar'} aria-pressed={c.anual} onClick={() => pune({ anual: true })}>
                Se repetă în fiecare an
              </Buton>
              <Buton
                varianta={c.anual ? 'secundar' : 'primar'}
                aria-pressed={!c.anual}
                onClick={() => {
                  // o perioadă anuală peste anul nou (29.11 → 07.01) devine 29.11 → 07.01 anul următor
                  const an = Number(c.de_la.slice(0, 4))
                  const peste = c.pana_la.slice(5) < c.de_la.slice(5)
                  pune({ anual: false, de_la: dataValida(c.de_la, false), pana_la: dataValida(`${peste ? an + 1 : an}${c.pana_la.slice(4)}`, false) })
                }}
              >
                O singură dată
              </Buton>
            </div>
            <p className="mt-1 text-xs text-ink-muted">
              {c.anual
                ? 'Revine în fiecare an între aceleași zile; poate trece peste anul nou (de ex. 29 noiembrie → 7 ianuarie).'
                : 'Se vede doar între datele alese, apoi nu mai revine.'}
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Camp eticheta="De la">
              {c.anual ? (
                <ZiLuna valoare={c.de_la} onSchimba={(v) => pune({ de_la: v })} />
              ) : (
                <input type="date" className={INPUT} value={c.de_la} onChange={(e) => pune({ de_la: e.target.value })} />
              )}
            </Camp>
            <Camp eticheta="Până la">
              {c.anual ? (
                <ZiLuna valoare={c.pana_la} onSchimba={(v) => pune({ pana_la: v })} />
              ) : (
                <input type="date" className={INPUT} min={c.de_la} value={c.pana_la} onChange={(e) => pune({ pana_la: e.target.value })} />
              )}
            </Camp>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Camp eticheta="Mișcarea">
              <select className={INPUT} value={c.miscare} onChange={(e) => pune({ miscare: e.target.value as Miscare })}>
                {(Object.keys(MISCARI) as Miscare[]).map((m) => <option key={m} value={m}>{MISCARI[m]}</option>)}
              </select>
            </Camp>
            <Camp eticheta="Direcția">
              <select className={INPUT} value={c.directie} onChange={(e) => pune({ directie: e.target.value as Ciorna['directie'] })}>
                <option value="dreapta">spre dreapta</option>
                <option value="stanga">spre stânga</option>
              </select>
            </Camp>
            <Camp eticheta="Durata unei treceri (secunde)">{numar('durata_s', 2, 600)}</Camp>
            <Camp eticheta="Înălțimea desenului (px)">{numar('inaltime_px', 16, 240)}</Camp>
            <Camp eticheta="Estompare (%)" ajutor="Un văl peste desen, ca textul să rămână lizibil.">{numar('estompare', 0, 80)}</Camp>
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
            <input type="checkbox" checked={c.activa} onChange={(e) => pune({ activa: e.target.checked })} />
            Activă
          </label>
        </div>

        <div className="space-y-3">
          <div className="hud text-accent">Previzualizare</div>
          <Previzualizare fundal={c.zona === 'fundal' ? publica : null} footer={c.zona === 'footer' ? publica : null} />
          <p className="text-xs text-ink-muted">
            Previzualizarea pe site arată tema doar în browserul tău, până apeși „Ieși”; nu se publică nimic.
          </p>
        </div>
      </div>
      {eroare && <div className="mt-4"><Mesaj ton="eroare">{eroare}</Mesaj></div>}
      {/* pe telefon: Salvează și Renunță unul lângă altul, previzualizarea pe tot rândul de dedesubt */}
      <div className="@container mt-4">
        <div className="grid grid-cols-2 gap-2 @md:flex @md:flex-wrap">
          <Buton varianta="primar" disabled={salveaza} onClick={trimite}>{salveaza ? 'Se salvează…' : 'Salvează'}</Buton>
          <Buton onClick={onRenunta}>Renunță</Buton>
          <Buton
            className="col-span-2"
            onClick={() => {
              previzualizeaza(publica)
              onPrevizualizare()
            }}
          >
            Previzualizează pe site
          </Buton>
        </div>
      </div>
    </Sectiune>
  )
}

const LUNI_LUNGI = ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie', 'octombrie', 'noiembrie', 'decembrie']
const ZILE_LUNA = [31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

/* Zi + lună, fără an: pentru temele care revin în fiecare an. Anul din valoare se păstrează. */
function ZiLuna({ valoare, onSchimba }: { valoare: string; onSchimba: (v: string) => void }) {
  const an = valoare.slice(0, 4)
  const luna = Number(valoare.slice(5, 7))
  const zi = Number(valoare.slice(8, 10))
  const scrie = (z: number, l: number) => {
    const ziua = Math.min(z, ZILE_LUNA[l - 1])
    onSchimba(dataValida(`${an}-${String(l).padStart(2, '0')}-${String(ziua).padStart(2, '0')}`, true))
  }
  return (
    <div className="flex gap-2">
      <select className={`${INPUT} w-24`} aria-label="Ziua" value={zi} onChange={(e) => scrie(Number(e.target.value), luna)}>
        {Array.from({ length: ZILE_LUNA[luna - 1] }, (_, i) => (
          <option key={i + 1} value={i + 1}>{i + 1}</option>
        ))}
      </select>
      <select className={INPUT} aria-label="Luna" value={luna} onChange={(e) => scrie(zi, Number(e.target.value))}>
        {LUNI_LUNGI.map((l, i) => (
          <option key={l} value={i + 1}>{l}</option>
        ))}
      </select>
    </div>
  )
}

/* Imaginile încărcate (PNG, GIF, WebP; cel mult 2 MB). */
function Imagini({ fisiere, onSchimbat }: { fisiere: Fisier[]; onSchimbat: () => void }) {
  const [lucreaza, setLucreaza] = useState(false)
  const [eroare, setEroare] = useState<string | null>(null)
  const [peste, setPeste] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  async function trimite(lista: FileList | null) {
    if (!lista?.length) return
    setLucreaza(true)
    setEroare(null)
    try {
      for (const f of Array.from(lista)) {
        const d = new FormData()
        d.append('fisier', f)
        await api.form('/api/admin/interfata/fisiere', d)
      }
      onSchimbat()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-a putut încărca.')
    } finally {
      setLucreaza(false)
      if (input.current) input.current.value = ''
    }
  }

  async function sterge(f: Fisier) {
    if (!window.confirm(`Ștergi imaginea „${f.nume}”?`)) return
    setEroare(null)
    try {
      await api.del(`/api/admin/interfata/fisiere/${f.id}`)
      onSchimbat()
    } catch (e) {
      setEroare(e instanceof ApiError ? e.message : 'Nu s-a putut șterge.')
    }
  }

  const drop = (e: DragEvent) => {
    e.preventDefault()
    setPeste(false)
    trimite(e.dataTransfer.files)
  }

  return (
    <Sectiune titlu="Imagini">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setPeste(true)
        }}
        onDragLeave={() => setPeste(false)}
        onDrop={drop}
        className={`pixel-frame-flat flex flex-col items-center gap-3 px-4 py-6 text-center text-sm ${peste ? 'bg-surface-2 text-gold' : 'text-ink-muted'}`}
      >
        <p>Trage aici un GIF, PNG sau WebP (cel mult 2 MB), de preferat pixel art pe fundal transparent.</p>
        <input
          ref={input}
          type="file"
          accept="image/png,image/gif,image/webp"
          multiple
          className="sr-only"
          id="incarca-imagine-tema"
          onChange={(e) => trimite(e.target.files)}
        />
        <label
          htmlFor="incarca-imagine-tema"
          className="pixel-frame pixel-press inline-flex min-h-11 cursor-pointer items-center bg-surface-2 px-4 py-2 text-sm font-semibold text-ink hover:text-gold"
        >
          {lucreaza ? 'Se încarcă…' : 'Alege fișiere'}
        </label>
      </div>
      {eroare && <div className="mt-3"><Mesaj ton="eroare">{eroare}</Mesaj></div>}
      {fisiere.length > 0 && (
        <ul className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {fisiere.map((f) => (
            <li key={f.id} className="space-y-2 bg-surface-2 p-2">
              <div className="flex h-24 items-center justify-center bg-canvas">
                <img src={f.url} alt="" className="tema-pixeli max-h-20 max-w-full" />
              </div>
              <div className="truncate text-xs text-ink" title={f.nume}>{f.nume}</div>
              <div className="text-xs text-ink-muted">{f.latime}×{f.inaltime} · {Math.ceil(f.marime / 1024)} KB</div>
              <button type="button" onClick={() => sterge(f)} className="min-h-11 text-xs text-coral hover:text-gold">
                șterge
              </button>
            </li>
          ))}
        </ul>
      )}
    </Sectiune>
  )
}

const URL_DEP = '/api/admin/interfata/departamente'
/* culorile site-ului, la un clic; oricare alta se alege din selectorul de culoare */
const PALETA_DEP = ['#4cc9f0', '#8be0ff', '#ffd23f', '#6ee06a', '#ff6b6b', '#f472b6', '#a78bfa', '#fb923c']

/* Departamentele voluntarilor: numele și culoarea lor (insignele din calendar, „Orarul meu”,
   panoul „Voluntari”). Cheia (din CSV-uri) nu se schimbă la redenumire. */
function Departamente() {
  const { data, eroare, reincarca } = useApi<Departament[]>(URL_DEP)
  const [nou, setNou] = useState({ nume: '', culoare: PALETA_DEP[0] })
  const [lucreaza, setLucreaza] = useState(false)
  const [mesaj, setMesaj] = useState<string | null>(null)

  async function fa(cerere: () => Promise<unknown>) {
    setLucreaza(true)
    setMesaj(null)
    try {
      await cerere()
      reincarca()
      reincarcaDepartamentele()
      return true
    } catch (e) {
      setMesaj(e instanceof ApiError ? e.message : 'Nu s-a putut salva.')
      return false
    } finally {
      setLucreaza(false)
    }
  }

  const muta = (i: number, cu: number) => {
    if (!data) return
    const ids = data.map((d) => d.id)
    ;[ids[i], ids[i + cu]] = [ids[i + cu], ids[i]]
    void fa(() => api.put(`${URL_DEP}/ordine`, { ids }))
  }

  return (
    <Sectiune titlu="Departamente">
      <p className="mb-4 text-sm text-ink-muted">
        Voluntarii își aleg departamentul din „Orarul meu”; culoarea apare pe insignele lor și pe evenimentele departamentului.
        Un departament oprit nu mai poate fi ales, dar evenimentele lui rămân.
      </p>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {mesaj && <div className="mb-3"><Mesaj ton="eroare">{mesaj}</Mesaj></div>}
      {!data ? (
        <SeIncarca />
      ) : (
        <ul className="@container space-y-3">
          {data.map((d, i) => (
            <RandDepartament
              key={`${d.id}-${d.nume}-${d.culoare}-${d.activ}`}
              d={d}
              lucreaza={lucreaza}
              sus={i > 0 ? () => muta(i, -1) : undefined}
              jos={i < data.length - 1 ? () => muta(i, 1) : undefined}
              onSalveaza={(v) => fa(() => api.put(`${URL_DEP}/${d.id}`, v))}
            />
          ))}
        </ul>
      )}
      <form
        className="@container mt-4"
        onSubmit={(e) => {
          e.preventDefault()
          void fa(() => api.post(URL_DEP, nou)).then((ok) => ok && setNou({ nume: '', culoare: PALETA_DEP[0] }))
        }}
      >
        <div className="flex flex-wrap items-end gap-3 bg-surface-2 p-3">
          <AlegeCuloare valoare={nou.culoare} onSchimba={(culoare) => setNou((v) => ({ ...v, culoare }))} />
          <label className="min-w-0 flex-1 basis-48">
            <span className="mb-1.5 block text-xs font-semibold text-ink">Departament nou</span>
            <input
              className={INPUT}
              maxLength={60}
              value={nou.nume}
              placeholder="de ex.: Relații externe"
              onChange={(e) => setNou((v) => ({ ...v, nume: e.target.value }))}
            />
          </label>
          <Buton type="submit" varianta="primar" className="w-full @md:w-auto" disabled={lucreaza || !nou.nume.trim()}>
            + Adaugă
          </Buton>
        </div>
      </form>
    </Sectiune>
  )
}

function RandDepartament({ d, lucreaza, sus, jos, onSalveaza }: {
  d: Departament
  lucreaza: boolean
  sus?: () => void
  jos?: () => void
  onSalveaza: (v: { nume: string; culoare: string; activ: boolean }) => Promise<boolean>
}) {
  const [v, setV] = useState({ nume: d.nume, culoare: d.culoare, activ: d.activ })
  const schimbat = v.nume !== d.nume || v.culoare !== d.culoare || v.activ !== d.activ
  const sageata = 'pixel-frame-flat flex h-11 w-11 items-center justify-center bg-surface text-ink-muted hover:text-accent disabled:opacity-30'
  return (
    <li className="flex flex-wrap items-center gap-3 bg-surface-2 p-3">
      <AlegeCuloare valoare={v.culoare} onSchimba={(culoare) => setV((x) => ({ ...x, culoare }))} />
      <div className="min-w-0 flex-1 basis-48">
        <input
          className={INPUT}
          aria-label={`Numele departamentului ${d.nume}`}
          maxLength={60}
          value={v.nume}
          onChange={(e) => setV((x) => ({ ...x, nume: e.target.value }))}
        />
        <span className="mt-1 block font-mono text-xs text-ink-muted">{d.cheie}</span>
      </div>
      <div className="flex w-full items-center gap-2 @md:w-auto">
        <label className="mr-auto flex min-h-11 items-center gap-2 text-sm text-ink @md:mr-1">
          <input type="checkbox" checked={v.activ} onChange={(e) => setV((x) => ({ ...x, activ: e.target.checked }))} />
          activ
        </label>
        <button type="button" className={sageata} disabled={!sus || lucreaza} onClick={sus} aria-label={`Mută ${d.nume} mai sus`}>
          <ChevronIcon className="h-4 w-4 -rotate-90" />
        </button>
        <button type="button" className={sageata} disabled={!jos || lucreaza} onClick={jos} aria-label={`Mută ${d.nume} mai jos`}>
          <ChevronIcon className="h-4 w-4 rotate-90" />
        </button>
        <Buton varianta="primar" disabled={!schimbat || lucreaza || !v.nume.trim()} onClick={() => void onSalveaza(v)}>
          Salvează
        </Buton>
      </div>
    </li>
  )
}

/* Pătratul culorii: deschide selectorul nativ; dedesubt, culorile site-ului la un clic. */
function AlegeCuloare({ valoare, onSchimba }: { valoare: string; onSchimba: (c: string) => void }) {
  const [deschis, setDeschis] = useState(false)
  const cutie = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!deschis) return
    const afara = (e: MouseEvent) => cutie.current && !cutie.current.contains(e.target as Node) && setDeschis(false)
    const tasta = (e: KeyboardEvent) => e.key === 'Escape' && setDeschis(false)
    document.addEventListener('mousedown', afara)
    document.addEventListener('keydown', tasta)
    return () => {
      document.removeEventListener('mousedown', afara)
      document.removeEventListener('keydown', tasta)
    }
  }, [deschis])
  return (
    <div ref={cutie} className="relative">
      <button
        type="button"
        onClick={() => setDeschis((x) => !x)}
        aria-expanded={deschis}
        aria-label={`Culoarea: ${valoare}`}
        title="Alege culoarea"
        className="pixel-frame-flat flex h-11 w-11 items-center justify-center bg-surface"
      >
        <span className="h-6 w-6" style={{ background: valoare }} aria-hidden="true" />
      </button>
      {deschis && (
        <div className="pixel-frame absolute left-0 top-full z-30 mt-2 w-56 space-y-2 bg-surface p-3">
          <div className="grid grid-cols-4 gap-2">
            {PALETA_DEP.map((c) => (
              <button
                key={c}
                type="button"
                onClick={() => {
                  onSchimba(c)
                  setDeschis(false)
                }}
                aria-label={c}
                className={`h-9 w-full ${c === valoare ? 'outline-2 outline-offset-2 outline-ink' : ''}`}
                style={{ background: c }}
              />
            ))}
          </div>
          <label className="flex min-h-11 items-center gap-2 text-xs text-ink-muted">
            <input type="color" value={valoare} onChange={(e) => onSchimba(e.target.value)} className="h-9 w-12 cursor-pointer bg-transparent" />
            altă culoare
          </label>
        </div>
      )}
    </div>
  )
}
