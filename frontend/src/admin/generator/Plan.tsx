import { useMemo, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { ElementNomenclator, LiniePlan, Nod, RaportRepartizare, Vocabular } from './api'
import { AlegeNomenclator } from './Nomenclator'

type Tip = LiniePlan['tip']
type Nivel = LiniePlan['nivel']
type Membru = { id: number; nume: string; max_ore: string; saptamani: string }
/* echipa: profesorii se împart pe grupe (repartizare automată);
   impreuna: toți la fiecare activitate: primul e titularul, ceilalți predau în săptămânile lor
   („1-7” titularul, „8-14” al doilea) sau, fără săptămâni, împreună cu el. */
type ModProfi = 'echipa' | 'impreuna'

const TIPURI: Record<Tip, string> = { curs: 'Curs', seminar: 'Seminar', laborator: 'Laborator', proiect: 'Proiect' }
const NIVELURI: Record<Nivel, string> = {
  formatiune: 'o dată, la toată formațiunea',
  grupa: 'la fiecare grupă',
  semigrupa: 'la fiecare semigrupă',
}

function niveluriPentru(n: Nod | undefined): Nivel[] {
  if (!n || n.tip === 'optional' || n.tip === 'semigrupa') return ['formatiune']
  if (n.tip === 'grupa') return ['formatiune', 'semigrupa']
  return ['formatiune', 'grupa', 'semigrupa']
}

type Componenta = {
  tip: Tip
  nivel: Nivel
  durata: string
  tipar: string
  saptamani: string
  categorie_sala: string
  sala: ElementNomenclator | null
  profesori: Membru[]
  mod: ModProfi
  legate: number[]
}

const goala = (tip: Tip): Componenta => ({
  tip,
  nivel: tip === 'curs' ? 'formatiune' : 'grupa',
  durata: tip === 'seminar' ? '1' : '2',
  tipar: 'saptamanal',
  saptamani: '',
  categorie_sala: '',
  sala: null,
  profesori: [],
  mod: 'echipa',
  legate: [],
})

function dinLinie(l: LiniePlan): Componenta {
  return {
    tip: l.tip,
    nivel: l.nivel,
    durata: String(l.durata),
    tipar: l.tipar,
    saptamani: l.saptamani ?? '',
    categorie_sala: l.categorie_sala ?? '',
    sala: l.id_sala_fixa ? { id: l.id_sala_fixa, nume: l.sala_fixa ?? '?', detaliu: null } : null,
    profesori: l.id_profesor
      ? [
          { id: l.id_profesor, nume: l.profesor ?? '?', max_ore: '', saptamani: '' },
          ...l.coprofesori.map((x) => ({ id: x.id_profesor, nume: x.nume, max_ore: '', saptamani: x.saptamani ?? '' })),
        ]
      : l.echipa.map((e) => ({ id: e.id_profesor, nume: e.nume, max_ore: e.max_ore?.toString() ?? '', saptamani: '' })),
    mod: l.coprofesori.length > 0 ? 'impreuna' : 'echipa',
    legate: l.legate.map((g) => g.id),
  }
}

/* Un singur profesor fără limită = titular (ține tot); „împreună” = titularul plus ceilalți la
   fiecare activitate; altfel echipă, repartizată automat. */
function corp(c: Componenta, id_materie: number, id_formatiune: number) {
  const impreuna = c.mod === 'impreuna' && c.profesori.length > 1
  const titular = impreuna || (c.profesori.length === 1 && !c.profesori[0].max_ore)
  return {
    id_materie,
    id_formatiune,
    tip: c.tip,
    nivel: c.nivel,
    durata: Number(c.durata),
    tipar: c.tipar,
    saptamani: c.saptamani || null,
    categorie_sala: c.categorie_sala || null,
    id_sala_fixa: c.sala?.id ?? null,
    id_profesor: titular ? c.profesori[0].id : null,
    echipa: titular ? [] : c.profesori.map((p) => ({ id_profesor: p.id, max_ore: p.max_ore ? Number(p.max_ore) : null })),
    coprofesori: impreuna ? c.profesori.slice(1).map((p) => ({ id_profesor: p.id, saptamani: p.saptamani.trim() || null })) : [],
    legate: c.nivel === 'formatiune' ? c.legate : [],
  }
}

/* Planul campaniei: pentru fiecare disciplină și formațiune, componentele ei (curs, seminar,
   laborator), fiecare cu un titular sau cu o echipă de profesori. „Desface” creează activitățile
   (de exemplu un laborator la fiecare din cele 4 grupe ale seriei), „Repartizează” alege din
   echipă profesorul fiecărei activități, echilibrat și în limita disponibilității. */
export function Plan({ pid, voc }: { pid: number; voc: Vocabular }) {
  const { data, eroare, reincarca } = useApi<LiniePlan[]>(`/api/admin/generator/${pid}/plan`)
  const str = useApi<{ an: string; noduri: Nod[] }>(`/api/admin/generator/${pid}/structura`)
  const [adaug, setAdaug] = useState(false)
  const [editata, setEditata] = useState<number | null>(null)
  const [filtru, setFiltru] = useState('')
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare' | 'avertisment'; text: string } | null>(null)
  const [raport, setRaport] = useState<RaportRepartizare | null>(null)
  const [doarGoale, setDoarGoale] = useState(true)

  const grupuri = useMemo(() => {
    const f = filtru.trim().toLowerCase()
    const m = new Map<string, LiniePlan[]>()
    for (const l of data ?? []) {
      const profi = [l.profesor ?? '', ...l.coprofesori.map((x) => x.nume), ...l.echipa.map((e) => e.nume)].join(' ')
      if (f && ![l.materie, l.formatiune, profi].some((x) => x.toLowerCase().includes(f))) continue
      const k = `${l.materie}|${l.formatiune}`
      m.set(k, [...(m.get(k) ?? []), l])
    }
    return [...m.entries()].sort(([a], [b]) => a.localeCompare(b, 'ro', { numeric: true }))
  }, [data, filtru])

  const fara = (data ?? []).reduce((s, l) => s + l.activitati.filter((a) => a.id_profesor === null).length, 0)
  const totalActivitati = (data ?? []).reduce((s, l) => s + l.activitati.length, 0)

  const desface = async () => {
    try {
      const r = await api.post<{ create: number; actualizate: number; sterse: number; fara_profesor: number; avertismente: string[] }>(
        `/api/admin/generator/${pid}/plan/expandeaza`,
      )
      setMesaj({
        ton: r.avertismente.length ? 'avertisment' : 'ok',
        text:
          `Activități: ${r.create} create, ${r.actualizate} actualizate, ${r.sterse} șterse; ${r.fara_profesor} așteaptă profesor.` +
          (r.avertismente.length ? ` ${r.avertismente.join(' · ')}` : ''),
      })
      reincarca()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const repartizeaza = async () => {
    try {
      const r = await api.post<RaportRepartizare>(`/api/admin/generator/${pid}/plan/repartizeaza`, { doar_goale: doarGoale })
      setRaport(r)
      setMesaj(null)
      reincarca()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const sterge = async (l: LiniePlan) => {
    if (!window.confirm(`Ștergi ${TIPURI[l.tip].toLowerCase()}ul de ${l.materie} (${l.formatiune}) și activitățile lui?`)) return
    try {
      await api.del(`/api/admin/generator/plan/${l.id}`)
      reincarca()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const noduri = str.data?.noduri ?? []
  return (
    <>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      {adaug && str.data && (
        <Disciplina
          pid={pid}
          voc={voc}
          noduri={noduri}
          onGata={() => {
            setAdaug(false)
            reincarca()
          }}
          onRenunta={() => setAdaug(false)}
        />
      )}
      <Sectiune
        titlu={`Planul${data ? ` (${data.length} componente, ${totalActivitati} activități)` : ''}`}
        actiuni={
          <div className="flex flex-wrap items-center gap-2">
            <Buton onClick={() => setAdaug(true)} disabled={adaug || !str.data}>
              + Disciplină
            </Buton>
            <Buton onClick={desface} disabled={!data?.length}>
              Desface în activități
            </Buton>
            <Buton varianta="primar" onClick={repartizeaza} disabled={!data?.length}>
              Repartizează profesorii
            </Buton>
          </div>
        }
      >
        <div className="mb-4 flex flex-wrap items-center gap-4">
          <input
            className={`${INPUT} max-w-md`}
            placeholder="caută disciplină, formațiune, profesor…"
            aria-label="Caută în plan"
            value={filtru}
            onChange={(e) => setFiltru(e.target.value)}
          />
          <label className="flex min-h-11 items-center gap-2 text-sm text-ink-muted">
            <input type="checkbox" className="h-4 w-4" checked={!doarGoale} onChange={(e) => setDoarGoale(!e.target.checked)} />
            repartizează din nou și activitățile care au deja profesor (nu și cele fixate de mână)
          </label>
        </div>
        {fara > 0 && (
          <div className="mb-4">
            <Mesaj ton="avertisment">{fara} activități n-au încă profesor: apasă „Repartizează profesorii”.</Mesaj>
          </div>
        )}
        {raport && <Raport r={raport} onInchide={() => setRaport(null)} />}
        {!data ? (
          <SeIncarca />
        ) : data.length === 0 ? (
          <p className="text-sm text-ink-muted">
            Planul e gol. Adaugă o disciplină (de exemplu un curs cu titular la o serie și laboratoare la fiecare grupă,
            cu o echipă de profesori) sau copiază planul dintr-o campanie trecută (Campanie nouă).
          </p>
        ) : (
          <div className="space-y-4">
            {grupuri.map(([k, linii]) => (
              <article key={k} className="bg-surface-2 p-3">
                <h3 className="mb-2 text-sm font-semibold text-ink">
                  {linii[0].materie} <span className="font-normal text-ink-muted">· {linii[0].formatiune}</span>
                </h3>
                <ul className="space-y-2">
                  {linii.map((l) =>
                    editata === l.id ? (
                      <li key={l.id}>
                        <EditorLinie
                          voc={voc}
                          noduri={noduri}
                          linie={l}
                          nod={noduri.find((n) => n.id === l.id_formatiune)}
                          onGata={() => {
                            setEditata(null)
                            reincarca()
                          }}
                          onRenunta={() => setEditata(null)}
                        />
                      </li>
                    ) : (
                      <RandLinie key={l.id} l={l} onEditeaza={() => setEditata(l.id)} onSterge={() => sterge(l)} />
                    ),
                  )}
                </ul>
              </article>
            ))}
          </div>
        )}
      </Sectiune>
    </>
  )
}

function RandLinie({ l, onEditeaza, onSterge }: { l: LiniePlan; onEditeaza: () => void; onSterge: () => void }) {
  const [deschis, setDeschis] = useState(false)
  const fara = l.activitati.filter((a) => a.id_profesor === null).length
  return (
    <li className="bg-canvas px-3 py-2 text-sm">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-semibold text-accent">{TIPURI[l.tip]}</span>
        <span className="text-ink-muted">
          {NIVELURI[l.nivel]} · {l.durata}h {l.tipar === 'bisaptamanal' ? 'din 2 în 2 săpt.' : 'săptămânal'}
          {l.saptamani ? ` · ${l.saptamani}` : ''}
          {l.sala_fixa ? ` · ${l.sala_fixa}` : ''}
          {l.legate.length > 0 ? ` · + ${l.legate.map((g) => g.nume).join(', ')}` : ''}
        </span>
        <span className="text-ink">
          {l.profesor ? (
            <>
              titular: {l.profesor}
              {l.coprofesori.map((x) => ` / ${x.nume}${x.saptamani ? ` (${x.saptamani})` : ''}`).join('')}
            </>
          ) : (
            <>
              echipă: {l.echipa.map((e) => e.nume + (e.max_ore ? ` (≤${e.max_ore}h)` : '')).join(', ')}
            </>
          )}
        </span>
        <span className="ml-auto flex items-center gap-1">
          <button
            type="button"
            className="min-h-10 px-2 font-mono text-xs text-ink-muted hover:text-ink"
            onClick={() => setDeschis((x) => !x)}
            aria-expanded={deschis}
          >
            {l.activitati.length}/{l.tinte} activități{fara ? ` · ${fara} fără profesor` : ''}
          </button>
          <button type="button" className="min-h-10 px-2 text-xs text-accent hover:text-gold" onClick={onEditeaza}>
            editează
          </button>
          <button
            type="button"
            className="min-h-10 px-2 text-xs text-ink-muted hover:text-coral"
            aria-label="Șterge componenta"
            onClick={onSterge}
          >
            ✕
          </button>
        </span>
      </div>
      {deschis && (
        <ul className="mt-2 grid gap-x-4 sm:grid-cols-2">
          {l.activitati.length === 0 && <li className="text-xs text-ink-muted">nedesfăcută încă</li>}
          {l.activitati.map((a) => (
            <li key={a.id} className="flex justify-between gap-2 border-b border-line/40 py-1 text-xs">
              <span className="text-ink-muted">{a.formatiune}</span>
              <span className={a.id_profesor ? 'text-ink' : 'text-gold'}>
                {a.profesor ?? 'fără profesor'} {a.fixat && <Insigna>fixat</Insigna>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </li>
  )
}

function Raport({ r, onInchide }: { r: RaportRepartizare; onInchide: () => void }) {
  return (
    <div className="mb-4 space-y-3 bg-canvas p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Mesaj ton={r.neatribuite.length || r.supraincarcati.length ? 'avertisment' : 'ok'}>
          {r.repartizate} activități repartizate ({r.schimbate} schimbate).
          {r.neatribuite.length > 0 && ` Fără profesor (echipa e plină): ${r.neatribuite.join(', ')}.`}
          {r.supraincarcati.length > 0 && ` Au mai multe ore decât disponibile: ${r.supraincarcati.join(', ')}.`}
        </Mesaj>
        <Buton onClick={onInchide}>Închide</Buton>
      </div>
      <table className="w-full max-w-xl text-left text-sm">
        <thead className="text-xs text-ink-muted">
          <tr>
            <th className="py-1 pr-3">Profesor</th>
            <th className="py-1 pr-3">Ore / săpt.</th>
            <th className="py-1">Ore disponibile</th>
          </tr>
        </thead>
        <tbody>
          {r.incarcare.map((p) => (
            <tr key={p.id} className="border-t border-line/40">
              <td className="py-1 pr-3 text-ink">{p.nume}</td>
              <td className={`py-1 pr-3 font-mono ${p.ore > p.disponibile ? 'text-coral' : ''}`}>{p.ore}</td>
              <td className="py-1 font-mono text-ink-muted">{p.disponibile}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* O disciplină nouă la o formațiune, cu componentele ei. */
function Disciplina({
  pid,
  voc,
  noduri,
  onGata,
  onRenunta,
}: {
  pid: number
  voc: Vocabular
  noduri: Nod[]
  onGata: () => void
  onRenunta: () => void
}) {
  const [materie, setMaterie] = useState<ElementNomenclator | null>(null)
  const [formatiune, setFormatiune] = useState('')
  const [comp, setComp] = useState<Componenta[]>([goala('curs'), goala('laborator')])
  const [eroare, setEroare] = useState<string | null>(null)
  const nod = noduri.find((n) => String(n.id) === formatiune)
  const permise = niveluriPentru(nod)
  const sortate = [...noduri]
    .filter((n) => n.tip !== 'semigrupa')
    .sort((a, b) => a.nume.localeCompare(b.nume, 'ro', { numeric: true }))

  const salveaza = async () => {
    setEroare(null)
    if (!materie || !nod) return setEroare('alege disciplina și formațiunea')
    try {
      for (const c of comp) {
        const nivel = permise.includes(c.nivel) ? c.nivel : 'formatiune'
        await api.post(`/api/admin/generator/${pid}/plan`, corp({ ...c, nivel }, materie.id, nod.id))
      }
      await api.post(`/api/admin/generator/${pid}/plan/expandeaza`)
      onGata()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }

  return (
    <Sectiune
      titlu="Disciplină nouă în plan"
      actiuni={
        <div className="flex gap-2">
          <Buton onClick={onRenunta}>Renunță</Buton>
          <Buton varianta="primar" onClick={salveaza} disabled={!materie || !nod || comp.length === 0}>
            Adaugă
          </Buton>
        </div>
      }
    >
      {eroare && (
        <div className="mb-4">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Camp eticheta="Disciplina">
          <AlegeNomenclator fel="materii" eticheta="Disciplina" ales={materie} onAlege={setMaterie} />
        </Camp>
        <Camp eticheta="Formațiunea" ajutor="seria (sau grupa, pachetul) la care se predă">
          <select className={INPUT} value={formatiune} onChange={(e) => setFormatiune(e.target.value)}>
            <option value="">(alege)</option>
            {sortate.map((n) => (
              <option key={n.id} value={n.id}>
                {n.nume} ({n.tip})
              </option>
            ))}
          </select>
        </Camp>
      </div>
      <div className="mt-4 space-y-3">
        {comp.map((c, i) => (
          <div key={i} className="bg-surface-2 p-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-sm font-semibold text-accent">{TIPURI[c.tip]}</span>
              <button
                type="button"
                className="min-h-10 px-2 text-xs text-ink-muted hover:text-coral"
                onClick={() => setComp((x) => x.filter((_, j) => j !== i))}
              >
                elimină
              </button>
            </div>
            <CampuriComponenta
              voc={voc}
              noduri={noduri}
              c={c}
              permise={permise}
              onSchimba={(nou) => setComp((x) => x.map((y, j) => (j === i ? nou : y)))}
            />
          </div>
        ))}
      </div>
      <div className="mt-3 flex flex-wrap gap-2">
        {(Object.keys(TIPURI) as Tip[]).map((t) => (
          <Buton key={t} onClick={() => setComp((x) => [...x, goala(t)])}>
            + {TIPURI[t]}
          </Buton>
        ))}
      </div>
    </Sectiune>
  )
}

function EditorLinie({
  voc,
  noduri,
  linie,
  nod,
  onGata,
  onRenunta,
}: {
  voc: Vocabular
  noduri: Nod[]
  linie: LiniePlan
  nod: Nod | undefined
  onGata: () => void
  onRenunta: () => void
}) {
  const [c, setC] = useState<Componenta>(dinLinie(linie))
  const [eroare, setEroare] = useState<string | null>(null)
  const salveaza = async () => {
    try {
      await api.put(`/api/admin/generator/plan/${linie.id}`, corp(c, linie.id_materie, linie.id_formatiune))
      onGata()
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  return (
    <div className="bg-canvas p-3">
      {eroare && (
        <div className="mb-3">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <CampuriComponenta voc={voc} noduri={noduri} c={c} permise={niveluriPentru(nod)} onSchimba={setC} cuTip />
      <p className="mt-2 text-xs text-ink-muted">După salvare, apasă „Desface în activități” ca modificarea să ajungă la activități.</p>
      <div className="mt-3 flex gap-2">
        <Buton onClick={onRenunta}>Renunță</Buton>
        <Buton varianta="primar" onClick={salveaza}>
          Salvează
        </Buton>
      </div>
    </div>
  )
}

function CampuriComponenta({
  voc,
  noduri,
  c,
  permise,
  onSchimba,
  cuTip,
}: {
  voc: Vocabular
  noduri: Nod[]
  c: Componenta
  permise: Nivel[]
  onSchimba: (c: Componenta) => void
  cuTip?: boolean
}) {
  const set = (k: keyof Componenta) => (e: { target: { value: string } }) => onSchimba({ ...c, [k]: e.target.value })
  const [prof, setProf] = useState<ElementNomenclator | null>(null)
  const impreuna = c.mod === 'impreuna' && c.profesori.length > 1
  const adaugaProf = (p: ElementNomenclator | null) => {
    if (p && !c.profesori.some((x) => x.id === p.id))
      onSchimba({ ...c, profesori: [...c.profesori, { id: p.id, nume: p.nume, max_ore: '', saptamani: '' }] })
    setProf(null)
  }
  return (
    <div className="space-y-3">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {cuTip && (
          <Camp eticheta="Tipul">
            <select className={INPUT} value={c.tip} onChange={set('tip')}>
              {(Object.keys(TIPURI) as Tip[]).map((t) => (
                <option key={t} value={t}>
                  {TIPURI[t]}
                </option>
              ))}
            </select>
          </Camp>
        )}
        <Camp eticheta="Se ține">
          <select className={INPUT} value={permise.includes(c.nivel) ? c.nivel : 'formatiune'} onChange={set('nivel')}>
            {permise.map((n) => (
              <option key={n} value={n}>
                {NIVELURI[n]}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Durata (ore)">
          <select className={INPUT} value={c.durata} onChange={set('durata')}>
            {[1, 2, 3, 4, 5, 6].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Frecvența">
          <select className={INPUT} value={c.tipar} onChange={set('tipar')}>
            <option value="saptamanal">săptămânal</option>
            <option value="bisaptamanal">din 2 în 2 săptămâni</option>
          </select>
        </Camp>
        <Camp eticheta="Săptămânile" ajutor="gol = tot semestrul">
          <input className={INPUT} value={c.saptamani} onChange={set('saptamani')} maxLength={80} placeholder="sapt 1-7" />
        </Camp>
        <Camp eticheta="Tipul de sală">
          <select className={INPUT} value={c.categorie_sala} onChange={set('categorie_sala')}>
            <option value="">după tipul activității</option>
            {Object.entries(voc.categorii).map(([k, t]) => (
              <option key={k} value={k}>
                {t}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Sală fixă" ajutor="opțional">
          <AlegeNomenclator fel="sali" eticheta="Sala fixă" ales={c.sala} onAlege={(s) => onSchimba({ ...c, sala: s })} />
        </Camp>
      </div>
      <div>
        <span className="mb-1.5 block text-xs font-semibold text-ink">
          Profesori{' '}
          <span className="font-normal text-ink-muted">
            {impreuna
              ? '(primul e titularul; ceilalți predau în săptămânile trecute, de exemplu 8-14, iar fără săptămâni predau împreună cu el)'
              : '(unul singur = titular, ține tot; mai mulți = echipă, repartizați automat pe grupe)'}
          </span>
        </span>
        {c.profesori.length > 1 && (
          <fieldset className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-ink-muted">
            <legend className="sr-only">Cum se împart profesorii</legend>
            <label className="flex min-h-10 items-center gap-2">
              <input type="radio" name={`mod-${c.tip}`} checked={!impreuna} onChange={() => onSchimba({ ...c, mod: 'echipa' })} />
              se împart pe grupe (echipă)
            </label>
            <label className="flex min-h-10 items-center gap-2">
              <input type="radio" name={`mod-${c.tip}`} checked={impreuna} onChange={() => onSchimba({ ...c, mod: 'impreuna' })} />
              predau toți la fiecare activitate (împreună sau pe săptămâni)
            </label>
          </fieldset>
        )}
        <ul className="mb-2 flex flex-wrap gap-2">
          {c.profesori.map((p, i) => (
            <li key={p.id} className="flex items-center gap-2 bg-canvas px-2 py-1 text-sm">
              <span className="text-ink">{p.nume}</span>
              {impreuna && i === 0 && <Insigna>titular</Insigna>}
              {impreuna && i > 0 && (
                <input
                  className="w-20 bg-surface px-1 font-mono text-xs text-ink"
                  aria-label={`Săptămânile în care predă ${p.nume}`}
                  placeholder="sapt 8-14"
                  value={p.saptamani}
                  onChange={(e) =>
                    onSchimba({ ...c, profesori: c.profesori.map((x) => (x.id === p.id ? { ...x, saptamani: e.target.value } : x)) })
                  }
                />
              )}
              {!impreuna && (
              <input
                className="w-16 bg-surface px-1 font-mono text-xs text-ink"
                aria-label={`Maxim ore pe săptămână pentru ${p.nume}`}
                placeholder="max h"
                inputMode="numeric"
                value={p.max_ore}
                onChange={(e) =>
                  onSchimba({
                    ...c,
                    profesori: c.profesori.map((x) => (x.id === p.id ? { ...x, max_ore: e.target.value.replace(/\D/g, '') } : x)),
                  })
                }
              />
              )}
              <button
                type="button"
                aria-label={`Scoate ${p.nume}`}
                className="min-h-8 px-1 text-xs text-ink-muted hover:text-coral"
                onClick={() => onSchimba({ ...c, profesori: c.profesori.filter((x) => x.id !== p.id) })}
              >
                ✕
              </button>
            </li>
          ))}
        </ul>
        <div className="max-w-sm">
          <AlegeNomenclator fel="profesori" eticheta="Adaugă un profesor" ales={prof} onAlege={adaugaProf} />
        </div>
      </div>
      {(permise.includes(c.nivel) ? c.nivel : 'formatiune') === 'formatiune' && (
        <Legate noduri={noduri} legate={c.legate} onSchimba={(legate) => onSchimba({ ...c, legate })} />
      )}
    </div>
  )
}

/* Formațiunile care mai participă: un curs comun mai multor serii, țintele unui pachet. */
function Legate({ noduri, legate, onSchimba }: { noduri: Nod[]; legate: number[]; onSchimba: (l: number[]) => void }) {
  const nume = new Map(noduri.map((n) => [n.id, n.nume]))
  const optiuni = noduri
    .filter((n) => n.tip !== 'optional' && !legate.includes(n.id))
    .sort((a, b) => a.nume.localeCompare(b.nume, 'ro', { numeric: true }))
  return (
    <div>
      <span className="mb-1.5 block text-xs font-semibold text-ink">
        Participă și <span className="font-normal text-ink-muted">(alte serii / grupe, curs comun, sau țintele pachetului)</span>
      </span>
      <ul className="mb-2 flex flex-wrap gap-2">
        {legate.map((id) => (
          <li key={id} className="flex items-center gap-1 bg-canvas px-2 py-1 text-sm text-ink">
            {nume.get(id) ?? '?'}
            <button
              type="button"
              aria-label={`Scoate ${nume.get(id) ?? ''}`}
              className="min-h-8 px-1 text-xs text-ink-muted hover:text-coral"
              onClick={() => onSchimba(legate.filter((x) => x !== id))}
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
      <select
        className={`${INPUT} max-w-sm`}
        aria-label="Adaugă o formațiune care participă"
        value=""
        onChange={(e) => e.target.value && onSchimba([...legate, Number(e.target.value)])}
      >
        <option value="">+ adaugă formațiune…</option>
        {optiuni.map((n) => (
          <option key={n.id} value={n.id}>
            {n.nume} ({n.tip})
          </option>
        ))}
      </select>
    </div>
  )
}
