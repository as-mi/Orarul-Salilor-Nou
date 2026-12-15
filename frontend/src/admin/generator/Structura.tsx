import { type ReactElement, useMemo, useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { Nod } from './api'
import { NumarInline } from './GeneratorView'
import { Nomenclatoare } from './Nomenclator'

const TIPURI: Record<Nod['tip'], string> = {
  specializare: 'specializare',
  serie: 'serie',
  grupa: 'grupă',
  semigrupa: 'semigrupă',
  optional: 'pachet',
}

/* Structura anului universitar al campaniei (formațiunile sunt pe an, comune ambelor semestre)
   și nomenclatoarele comune. Numele urmează orarul („Seria 14”, „Grupa 141”, „Grupa 141 Gr_1”),
   ca un import CSV ulterior să le recunoască. */
export function Structura({ pid }: { pid: number }) {
  const { data, eroare, reincarca } = useApi<{ an: string; noduri: Nod[] }>(`/api/admin/generator/${pid}/structura`)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)

  const arbore = useMemo(() => {
    const copii = new Map<number | null, Nod[]>()
    for (const n of data?.noduri ?? []) {
      const p = n.parinte !== null && data?.noduri.some((x) => x.id === n.parinte) ? n.parinte : null
      copii.set(p, [...(copii.get(p) ?? []), n])
    }
    for (const l of copii.values()) l.sort((a, b) => a.nume.localeCompare(b.nume, 'ro', { numeric: true }))
    return copii
  }, [data])

  const actiune = async (f: () => Promise<unknown>, ok?: string) => {
    try {
      await f()
      if (ok) setMesaj({ ton: 'ok', text: ok })
      reincarca()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    }
  }

  const randuri = (parinte: number | null, adancime: number): ReactElement[] =>
    (arbore.get(parinte) ?? []).flatMap((n) => [
      <li key={n.id} className="flex min-h-10 flex-wrap items-center gap-2 border-b border-line/40 py-1 text-sm">
        <span style={{ paddingLeft: `${adancime * 1.25}rem` }} className="min-w-0 flex-1 truncate text-ink">
          {n.nume} <Insigna ton={n.tip === 'optional' ? 'avertisment' : 'info'}>{TIPURI[n.tip]}</Insigna>
        </span>
        {(n.tip === 'grupa' || n.tip === 'semigrupa') && !arbore.get(n.id)?.length && (
          <NumarInline
            eticheta={`Studenți ${n.nume}`}
            valoare={n.nr_studenti}
            gol="stud."
            onSalveaza={(v) => actiune(() => api.put(`/api/admin/generator/structura/noduri/${n.id}`, { nr_studenti: v }))}
          />
        )}
        <button
          type="button"
          className="min-h-10 px-2 text-xs text-accent hover:text-gold"
          onClick={() => {
            const nume = window.prompt('Numele nou', n.nume)
            if (nume && nume.trim() !== n.nume)
              actiune(() => api.put(`/api/admin/generator/structura/noduri/${n.id}`, { nume }))
          }}
        >
          redenumește
        </button>
        <button
          type="button"
          aria-label={`Șterge ${n.nume}`}
          className="min-h-10 px-2 text-xs text-ink-muted hover:text-coral"
          onClick={() =>
            window.confirm(`Ștergi ${n.nume}?`) &&
            actiune(() => api.del(`/api/admin/generator/structura/noduri/${n.id}`), `${n.nume} a fost ștearsă.`)
          }
        >
          ✕
        </button>
      </li>,
      ...randuri(n.id, adancime + 1),
    ])

  return (
    <>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      <div className="grid gap-6 lg:grid-cols-2">
        <SerieNoua pid={pid} onGata={(t) => actiune(async () => {}, t)} />
        {data && <NodNou pid={pid} noduri={data.noduri} onGata={(t) => actiune(async () => {}, t)} />}
      </div>
      <Sectiune titlu={`Formațiunile anului${data ? ` ${data.an} (${data.noduri.length})` : ''}`}>
        {!data ? (
          <SeIncarca />
        ) : data.noduri.length === 0 ? (
          <p className="text-sm text-ink-muted">
            Anul nu are încă formațiuni. Adaugă o serie, copiază structura dintr-o campanie trecută (Campanie nouă) sau
            încarcă un orar.
          </p>
        ) : (
          <ul className="max-h-[36rem] overflow-y-auto">{randuri(null, 0)}</ul>
        )}
        <p className="mt-3 text-xs text-ink-muted">
          Formațiunile folosite (ore publicate, cerințe, plan, conturi, formațiuni sub ele) nu se pot șterge.
        </p>
      </Sectiune>
      <Nomenclatoare />
    </>
  )
}

function SerieNoua({ pid, onGata }: { pid: number; onGata: (text: string) => void }) {
  const [f, setF] = useState({ specializare: 'INFO', serie: '', grupe: '4', semigrupe: '0', nr_studenti: '' })
  const [eroare, setEroare] = useState<string | null>(null)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }))
  const creeaza = async () => {
    setEroare(null)
    try {
      const r = await api.post<{ create: number }>(`/api/admin/generator/${pid}/structura/serie`, {
        specializare: f.specializare,
        serie: f.serie.trim(),
        grupe: Number(f.grupe),
        semigrupe: Number(f.semigrupe),
        nr_studenti: f.nr_studenti ? Number(f.nr_studenti) : null,
      })
      onGata(r.create ? `Seria ${f.serie}: ${r.create} formațiuni create.` : `Seria ${f.serie} exista deja, cu tot cu grupe.`)
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  const nr = /^\d{2}$/.test(f.serie.trim()) ? f.serie.trim() : '14'
  return (
    <Sectiune titlu="Serie nouă">
      {eroare && (
        <div className="mb-3">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Camp eticheta="Specializarea" ajutor="codul din orar: INFO, MATE, CTI…">
          <input className={INPUT} value={f.specializare} onChange={set('specializare')} maxLength={40} />
        </Camp>
        <Camp eticheta="Seria" ajutor="două cifre; prima e anul de studiu">
          <input className={INPUT} value={f.serie} onChange={set('serie')} inputMode="numeric" maxLength={2} placeholder="14" />
        </Camp>
        <Camp eticheta="Grupe">
          <select className={INPUT} value={f.grupe} onChange={set('grupe')}>
            {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Semigrupe pe grupă">
          <select className={INPUT} value={f.semigrupe} onChange={set('semigrupe')}>
            {[0, 1, 2, 3, 4].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Studenți pe grupă" ajutor="opțional; se împart pe semigrupe">
          <input className={INPUT} value={f.nr_studenti} onChange={set('nr_studenti')} inputMode="numeric" />
        </Camp>
      </div>
      <p className="mt-3 text-xs text-ink-muted">
        Creează „Seria {nr}” cu „Grupa {nr}1” … „Grupa {nr}
        {f.grupe}”{Number(f.semigrupe) > 0 ? `, fiecare cu Gr_1 … Gr_${f.semigrupe}` : ''}.
      </p>
      <div className="mt-3">
        <Buton varianta="primar" onClick={creeaza} disabled={!/^\d{2}$/.test(f.serie.trim())}>
          Creează seria
        </Buton>
      </div>
    </Sectiune>
  )
}

function NodNou({ pid, noduri, onGata }: { pid: number; noduri: Nod[]; onGata: (text: string) => void }) {
  const [f, setF] = useState({ nume: '', tip: 'grupa', parinte: '' })
  const [eroare, setEroare] = useState<string | null>(null)
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }))
  const parinti = noduri
    .filter((n) => n.tip !== 'optional' && n.tip !== 'semigrupa')
    .sort((a, b) => a.nume.localeCompare(b.nume, 'ro', { numeric: true }))
  const creeaza = async () => {
    setEroare(null)
    try {
      const r = await api.post<Nod & { existent: boolean }>(`/api/admin/generator/${pid}/structura/noduri`, {
        nume: f.nume,
        tip: f.tip,
        parinte: f.parinte ? Number(f.parinte) : null,
      })
      setF((x) => ({ ...x, nume: '' }))
      onGata(r.existent ? `${r.nume} exista deja.` : `Adăugat: ${r.nume}.`)
    } catch (e) {
      setEroare((e as Error).message)
    }
  }
  return (
    <Sectiune titlu="Formațiune individuală">
      {eroare && (
        <div className="mb-3">
          <Mesaj ton="eroare">{eroare}</Mesaj>
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        <Camp eticheta="Tipul">
          <select className={INPUT} value={f.tip} onChange={set('tip')}>
            {Object.entries(TIPURI).map(([k, t]) => (
              <option key={k} value={k}>
                {t}
              </option>
            ))}
          </select>
        </Camp>
        <Camp eticheta="Sub" ajutor="pachetele și specializările stau de obicei la rădăcină">
          <select className={INPUT} value={f.parinte} onChange={set('parinte')}>
            <option value="">(la rădăcină)</option>
            {parinti.map((n) => (
              <option key={n.id} value={n.id}>
                {n.nume} ({TIPURI[n.tip]})
              </option>
            ))}
          </select>
        </Camp>
        <div className="sm:col-span-2">
          <Camp eticheta="Numele" ajutor="de exemplu „Master 410 (SAL)” sau „Optionale an II - INFO”">
            <input className={INPUT} value={f.nume} onChange={set('nume')} maxLength={160} />
          </Camp>
        </div>
      </div>
      <div className="mt-3">
        <Buton onClick={creeaza} disabled={!f.nume.trim()}>
          Adaugă
        </Buton>
      </div>
    </Sectiune>
  )
}
