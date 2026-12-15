import { useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, Cifra, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import type { Resurse, StareGen, Vocabular } from './api'
import { NumarInline } from './GeneratorView'

const TON = { eroare: 'eroare', avertisment: 'avertisment', info: 'info' } as const

/* Pregătirea datelor: cerințele (preluate din orarul publicat), sălile, numărul de studenți,
   pachetele de opționale și preverificările care spun ce lipsește. */
export function Pregatire({ pid, voc }: { pid: number; voc: Vocabular }) {
  const stare = useApi<StareGen>(`/api/admin/generator/${pid}/stare`)
  const res = useApi<Resurse>(`/api/admin/generator/${pid}/resurse`)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [lucreaza, setLucreaza] = useState(false)

  const ruleaza = async (f: () => Promise<string>) => {
    setLucreaza(true)
    try {
      setMesaj({ ton: 'ok', text: await f() })
      stare.reincarca()
      res.reincarca()
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setLucreaza(false)
    }
  }

  const preia = () => {
    if (
      stare.data?.cerinte &&
      !window.confirm('Cerințele existente și toate variantele perioadei vor fi înlocuite. Continui?')
    )
      return
    ruleaza(async () => {
      const r = await api.post<{ activitati: number; cost: number; incalcari: number }>(
        `/api/admin/generator/${pid}/preia`,
      )
      return `${r.activitati} cerințe preluate. Orarul actual are costul ${r.cost} și ${r.incalcari} încălcări ale regulilor generatorului.`
    })
  }

  const salveaza = (url: string, body: unknown) =>
    api.put(url, body).then(
      () => {
        stare.reincarca()
        res.reincarca()
      },
      (e: Error) => setMesaj({ ton: 'eroare', text: e.message }),
    )

  const s = stare.data
  const erori = s?.preverificari.filter((c) => c.nivel === 'eroare') ?? []

  return (
    <>
      {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
      <Sectiune
        titlu="Cerințele"
        actiuni={
          <Buton varianta={s?.cerinte ? 'secundar' : 'primar'} disabled={lucreaza} onClick={preia}>
            {s?.cerinte ? 'Preia din nou din orarul publicat' : 'Preia cerințele din orarul publicat'}
          </Buton>
        }
      >
        {stare.eroare && <Mesaj ton="eroare">{stare.eroare}</Mesaj>}
        {!s ? (
          <SeIncarca />
        ) : (
          <div className="space-y-4">
            <p className="text-sm text-ink-muted">
              Fiecare activitate din orarul publicat devine o cerință: materia, tipul, durata, formațiunea, profesorul,
              tipul de sală. Generatorul păstrează cerințele și alege ziua, ora, paritatea și sala.
            </p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
              <Cifra eticheta="cerințe" valoare={s.cerinte} />
              <Cifra eticheta="grupe / semigrupe" valoare={s.atomi} />
              <Cifra eticheta="profesori" valoare={s.profesori} />
              <Cifra eticheta="săli" valoare={s.sali} />
              <Cifra eticheta="pachete" valoare={s.pachete} />
              <Cifra eticheta="straturi de săptămâni" valoare={s.straturi.length} />
            </div>
            {s.preverificari.length > 0 && (
              <div className="space-y-2">
                <h3 className="hud text-gold">Preverificări</h3>
                {erori.length === 0 && s.cerinte > 0 && (
                  <Mesaj ton="ok">Nicio cerință sigur imposibilă. Generatorul poate porni.</Mesaj>
                )}
                {s.preverificari.map((c, i) => (
                  <Mesaj key={i} ton={TON[c.nivel]}>
                    {c.mesaj}
                  </Mesaj>
                ))}
              </div>
            )}
          </div>
        )}
      </Sectiune>

      {res.data && (
        <>
          <Sali res={res.data} voc={voc} onSalveaza={salveaza} />
          <Studenti pid={pid} res={res.data} onGata={(t) => ruleaza(async () => t)} onSalveaza={salveaza} />
          <Pachete res={res.data} onSalveaza={salveaza} />
        </>
      )}
    </>
  )
}

function Sali({
  res,
  voc,
  onSalveaza,
}: {
  res: Resurse
  voc: Vocabular
  onSalveaza: (url: string, body: unknown) => void
}) {
  return (
    <Sectiune titlu="Săli">
      <p className="mb-4 text-sm text-ink-muted">
        Categoria se deduce din nume (Amf → amfiteatru, L → laborator, S → seminar) dacă nu o alegi. Fără capacitate,
        sala primește orice activitate din categoria ei. Corpul clădirii contează la schimbările de corp între ore
        legate.
      </p>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="text-xs text-ink-muted">
            <tr>
              <th className="py-2 pr-3">Sala</th>
              <th className="py-2 pr-3">Categoria</th>
              <th className="py-2 pr-3">Locuri</th>
              <th className="py-2 pr-3">Corp</th>
            </tr>
          </thead>
          <tbody>
            {res.sali.map((s) => (
              <tr key={s.id} className="border-t border-line/50">
                <td className="py-1.5 pr-3 text-ink">
                  {s.nume}
                  {s.blocata && (
                    <span className="ml-2">
                      <Insigna ton="avertisment">blocată</Insigna>
                    </span>
                  )}
                </td>
                <td className="py-1.5 pr-3">
                  <select
                    aria-label={`Categoria sălii ${s.nume}`}
                    className={`${INPUT} min-w-52`}
                    value={s.categorie_setata ?? ''}
                    onChange={(e) =>
                      onSalveaza(`/api/admin/generator/sali/${s.id}`, { categorie: e.target.value || null })
                    }
                  >
                    <option value="">implicit: {voc.categorii[s.categorie] ?? s.categorie}</option>
                    {Object.entries(voc.categorii).map(([k, t]) => (
                      <option key={k} value={k}>
                        {t}
                      </option>
                    ))}
                  </select>
                </td>
                <td className="py-1.5 pr-3">
                  <NumarInline
                    eticheta={`Locuri în ${s.nume}`}
                    valoare={s.nr_locuri}
                    onSalveaza={(v) => onSalveaza(`/api/admin/generator/sali/${s.id}`, { nr_locuri: v })}
                  />
                </td>
                <td className="py-1.5 pr-3">
                  <TextInline
                    eticheta={`Corpul sălii ${s.nume}`}
                    valoare={s.corp}
                    onSalveaza={(v) => onSalveaza(`/api/admin/generator/sali/${s.id}`, { corp: v })}
                  />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Sectiune>
  )
}

function TextInline({
  valoare,
  onSalveaza,
  eticheta,
}: {
  valoare: string | null
  onSalveaza: (v: string | null) => void
  eticheta: string
}) {
  const [text, setText] = useState(valoare ?? '')
  return (
    <input
      aria-label={eticheta}
      placeholder="-"
      maxLength={40}
      className={`${INPUT} w-28`}
      value={text}
      onChange={(e) => setText(e.target.value)}
      onBlur={() => (text.trim() || null) !== valoare && onSalveaza(text.trim() || null)}
      onKeyDown={(e) => e.key === 'Enter' && (e.target as HTMLInputElement).blur()}
    />
  )
}

function Studenti({
  pid,
  res,
  onGata,
  onSalveaza,
}: {
  pid: number
  res: Resurse
  onGata: (text: string) => void
  onSalveaza: (url: string, body: unknown) => void
}) {
  const [grupa, setGrupa] = useState('28')
  const [semigrupa, setSemigrupa] = useState('14')
  const [doarGoale, setDoarGoale] = useState(true)
  const [lista, setLista] = useState(false)
  const lipsa = res.grupe.filter((g) => !g.nr_studenti).length

  const aplica = async () => {
    const r = await api.post<{ actualizate: number }>(`/api/admin/generator/${pid}/grupe/studenti`, {
      grupa: grupa ? Number(grupa) : null,
      semigrupa: semigrupa ? Number(semigrupa) : null,
      doar_goale: doarGoale,
    })
    onGata(`Numărul de studenți a fost setat la ${r.actualizate} grupe și semigrupe.`)
  }

  return (
    <Sectiune titlu="Numărul de studenți">
      <p className="mb-4 text-sm text-ink-muted">
        Numărul de studenți al fiecărei grupe (sau semigrupe) intră în capacitatea sălilor și în ponderi: o fereastră la o
        serie mare costă mai mult decât la o semigrupă. {lipsa > 0 ? `${lipsa} din ${res.grupe.length} nu au număr.` : 'Toate au număr.'}
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <div className="w-32">
          <Camp eticheta="Grupă (fără semigrupe)">
            <input className={INPUT} inputMode="numeric" value={grupa} onChange={(e) => setGrupa(e.target.value.replace(/\D/g, ''))} />
          </Camp>
        </div>
        <div className="w-32">
          <Camp eticheta="Semigrupă">
            <input className={INPUT} inputMode="numeric" value={semigrupa} onChange={(e) => setSemigrupa(e.target.value.replace(/\D/g, ''))} />
          </Camp>
        </div>
        <label className="flex min-h-11 items-center gap-2 text-sm text-ink">
          <input type="checkbox" checked={doarGoale} onChange={(e) => setDoarGoale(e.target.checked)} />
          doar unde lipsește
        </label>
        <Buton onClick={aplica}>Aplică tuturor</Buton>
        <Buton onClick={() => setLista((x) => !x)} aria-expanded={lista}>
          {lista ? 'Ascunde lista' : 'Editează pe rând'}
        </Buton>
      </div>
      {lista && (
        <ul className="mt-4 grid gap-x-6 gap-y-1 sm:grid-cols-2 lg:grid-cols-3">
          {res.grupe.map((g) => (
            <li key={g.id} className="flex items-center justify-between gap-3 border-t border-line/50 py-1">
              <span className="truncate text-sm text-ink">{g.nume}</span>
              <NumarInline
                eticheta={`Studenți în ${g.nume}`}
                valoare={g.nr_studenti}
                onSalveaza={(v) => onSalveaza(`/api/admin/generator/grupe/${g.id}`, { nr_studenti: v })}
              />
            </li>
          ))}
        </ul>
      )}
    </Sectiune>
  )
}

function Pachete({ res, onSalveaza }: { res: Resurse; onSalveaza: (url: string, body: unknown) => void }) {
  return (
    <Sectiune titlu="Pachete de opționale">
      <p className="mb-4 text-sm text-ink-muted">
        Câte materii alege un student din pachet. Cu 1, cursurile pachetului pot sta în paralel (studentul ia doar
        unul); cu mai multe, cursurile nu se suprapun între ele.
      </p>
      <ul className="grid gap-x-6 gap-y-1 md:grid-cols-2">
        {res.pachete.map((p) => (
          <li key={p.id} className="flex items-center justify-between gap-3 border-t border-line/50 py-1">
            <span className="min-w-0 text-sm text-ink">{p.nume}</span>
            <NumarInline
              eticheta={`Alegeri în ${p.nume}`}
              valoare={p.alegeri}
              max={20}
              onSalveaza={(v) => v && onSalveaza(`/api/admin/generator/pachete/${p.id}`, { alegeri: v })}
            />
          </li>
        ))}
      </ul>
    </Sectiune>
  )
}
