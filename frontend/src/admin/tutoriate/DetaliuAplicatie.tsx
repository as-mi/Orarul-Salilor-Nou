import { useState } from 'react'
import { api, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca } from '../ui'
import { GrilaDisponibilitate } from '../../tutoriate/GrilaDisponibilitate'
import {
  STARI_APLICATIE, STARI_DEROGARE, TIPURI_SALA_APLICATIE, URL_ADMIN, oreRamase, type AplicatieDetaliu, type MaterieAplicatie, type StareAplicatie,
} from '../../tutoriate/api'
import { ORE, ZILE } from './GrilaPlanificare'

/* Detaliile unei aplicații: răspunsurile, materiile (cu derogările) și disponibilitatea, plus
   evaluarea: starea, nota internă, derogările și alocarea pe poziții (doar pentru acceptați). */

const STARI: StareAplicatie[] = ['in_asteptare', 'acceptat', 'asteptare', 'respins']
const bifa = 'h-4 w-4 accent-[var(--color-accent)]'

const alocabil = (m: MaterieAplicatie) => m.eligibil || m.fortat || m.stare_derogare === 'aprobata'

function RandMaterie({ m, a, trimite }: { m: MaterieAplicatie; a: AplicatieDetaliu; trimite: (url: string, corp: unknown) => Promise<void> }) {
  const [nota, setNota] = useState('')
  const [forteaza, setForteaza] = useState(false)
  const url = `${URL_ADMIN}/aplicatii/${a.id}/materii/${m.id_pozitie}`
  const alocate = a.materii.filter((x) => x.alocat).map((x) => x.id_pozitie)

  return (
    <li className="space-y-2 bg-surface-2 p-2">
      <div className="space-y-1">
        <div className="flex flex-wrap items-center gap-2 text-sm text-ink">
          <span className="font-semibold">{m.materie}</span>
          <Insigna ton={m.eligibil || m.fortat ? 'ok' : 'avertisment'}>{m.eligibil ? 'eligibil' : m.fortat ? 'eligibil (forțat)' : 'neeligibil'}</Insigna>
          {m.stare_derogare && <Insigna ton={m.stare_derogare === 'aprobata' ? 'ok' : m.stare_derogare === 'respinsa' ? 'eroare' : 'avertisment'}>{STARI_DEROGARE[m.stare_derogare]}</Insigna>}
          <Insigna ton={m.stare === 'acceptat' ? 'ok' : m.stare === 'respins' ? 'eroare' : 'info'}>{STARI_APLICATIE[m.stare]}</Insigna>
        </div>
        <p className="text-xs text-ink-muted">
          nota {m.nota_obtinuta ?? '—'}{m.profesor ? ` (la ${m.profesor})` : ''} · {m.tip_sala === 'oricare' ? 'sala nu contează' : m.tip_sala ? TIPURI_SALA_APLICATIE[m.tip_sala].toLowerCase() : 'sală nespecificată'}
        </p>
      </div>
      {m.justificare && <p className="whitespace-pre-wrap text-xs text-ink-muted">Justificare: „{m.justificare}”</p>}
      <div className="flex flex-wrap items-center gap-2">
        {m.stare !== 'acceptat' && a.stare !== 'respins' && (
          <Buton varianta="primar" onClick={() => void trimite(url, { decizie: 'acceptat' })}>Acceptă la materie</Buton>
        )}
        {a.stare === 'acceptat' && m.stare !== 'respins' && (
          <Buton varianta="pericol" onClick={() => void trimite(url, { decizie: 'respins' })}>Respinge la materie</Buton>
        )}
        {m.stare_derogare && m.stare_derogare !== 'aprobata' && (
          <Buton onClick={() => void trimite(url, { stare: 'aprobata' })}>Aprobă derogarea</Buton>
        )}
        {m.stare_derogare && m.stare_derogare !== 'respinsa' && (
          <Buton varianta="pericol" onClick={() => void trimite(url, { stare: 'respinsa' })}>
            Respinge derogarea
          </Buton>
        )}
        {!m.eligibil && !m.fortat && !forteaza && <Buton onClick={() => setForteaza(true)}>Forțează eligibilitatea</Buton>}
        {m.fortat && <Buton onClick={() => void trimite(url, { fortat: false })}>Retrage forțarea</Buton>}
        {m.stare === 'acceptat' && (
          <label className={`flex min-h-11 items-center gap-2 text-sm text-ink sm:ml-auto ${alocabil(m) ? '' : 'opacity-50'}`}>
            <input
              type="checkbox"
              className={bifa}
              disabled={!alocabil(m)}
              checked={m.alocat}
              onChange={() => void trimite(`${URL_ADMIN}/aplicatii/${a.id}/alocare`, { id_pozitii: m.alocat ? alocate.filter((x) => x !== m.id_pozitie) : [...alocate, m.id_pozitie] })}
            />
            Sigur ține tutoriatul
          </label>
        )}
      </div>
      {forteaza && (
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-0 flex-1 basis-56">
            <Camp eticheta="Nota (obligatorie)">
              <input className={INPUT} value={nota} maxLength={500} onChange={(e) => setNota(e.target.value)} />
            </Camp>
          </div>
          <Buton varianta="primar" disabled={!nota.trim()} onClick={() => void trimite(url, { fortat: true, nota }).then(() => setForteaza(false))}>
            Forțează
          </Buton>
          <Buton onClick={() => setForteaza(false)}>Renunță</Buton>
        </div>
      )}
    </li>
  )
}

export function DetaliuAplicatie({ id, onSchimbat }: { id: number; cid: number; onSchimbat: () => void }) {
  const { data: a, setData, eroare } = useApi<AplicatieDetaliu>(`${URL_ADMIN}/aplicatii/${id}`)
  const [nota, setNota] = useState<string | null>(null)
  const [greseala, setGreseala] = useState<string | null>(null)
  const [punctaj, setPunctaj] = useState<string | null>(null)

  const puncteaza = async (v: string) => {
    if (!a) return
    const nou = v.trim() === '' ? null : Number(v)
    if (nou !== null && (!Number.isInteger(nou) || nou < 1 || nou > 10)) return setGreseala('Punctajul e un număr întreg între 1 și 10.')
    try {
      const r = await api.put<{ punctaj: number | null }>(`${URL_ADMIN}/aplicatii/${a.id}/punctaj`, { punctaj: nou })
      setData({ ...a, punctaj: r.punctaj })
      setPunctaj(null)
      setGreseala(null)
      onSchimbat()
    } catch (e) {
      setGreseala((e as Error).message)
    }
  }

  const trimite = async (url: string, corp: unknown) => {
    try {
      setData(await api.put<AplicatieDetaliu>(url, corp))
      setGreseala(null)
      onSchimbat()
    } catch (e) {
      setGreseala((e as Error).message)
    }
  }

  if (eroare) return <Mesaj ton="eroare">{eroare}</Mesaj>
  if (!a) return <SeIncarca />
  const notaCurenta = nota ?? a.nota ?? ''

  return (
    <div className="space-y-4 bg-canvas p-3">
      <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-[max-content_1fr]">
        <dt className="text-ink-muted">Email</dt>
        <dd className="break-all text-ink">{a.email ?? '—'}</dd>
        <dt className="text-ink-muted">Contact</dt>
        <dd className="break-all text-ink">{[a.telefon, a.email_contact].filter(Boolean).join(' · ') || '—'}</dd>
        <dt className="text-ink-muted">Ore de practică rămase</dt>
        <dd className="text-ink">{oreRamase(a.ore_practica, a.ore_practica_maxime)}</dd>
        <dt className="text-ink-muted">Predă în engleză</dt>
        <dd className="text-ink">
          {a.preda_engleza ? 'da' : 'nu'}
          {a.certificat && (
            <>
              {' · '}
              <a href={`${URL_ADMIN}/aplicatii/${a.id}/certificat`} className="font-semibold text-accent underline">
                certificat ({a.certificat.nume})
              </a>
            </>
          )}
        </dd>
        <dt className="text-ink-muted">Vrea să țină cu</dt>
        <dd className="break-all text-ink">{a.prieteni.length ? a.prieteni.join(', ') : '—'}</dd>
        <dt className="text-ink-muted">Grupa</dt>
        <dd className="text-ink">
          {a.grupa ?? '—'}
          {a.an_studiu && `, anul ${a.an_studiu}`}
        </dd>
      </dl>

      <div className="space-y-2">
        <h4 className="hud text-gold">Evaluare</h4>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Starea aplicației">
          {STARI.map((st) => (
            <Buton key={st} varianta={a.stare === st ? 'primar' : 'secundar'} aria-pressed={a.stare === st} onClick={() => a.stare !== st && void trimite(`${URL_ADMIN}/aplicatii/${a.id}`, { stare: st })}>
              {STARI_APLICATIE[st]}
            </Buton>
          ))}
        </div>
        <div className="w-56">
          <Camp eticheta="Punctaj motivație și recomandare" ajutor="1–10; criteriu de selecție (tab-ul Selecție).">
            <input
              type="number"
              min={1}
              max={10}
              step={1}
              className={INPUT}
              value={punctaj ?? a.punctaj?.toString() ?? ''}
              onChange={(e) => setPunctaj(e.target.value)}
              onBlur={() => punctaj !== null && void puncteaza(punctaj)}
            />
          </Camp>
        </div>
        <Camp eticheta="Notă internă" ajutor="Aplicantul nu o vede.">
          <textarea className={`${INPUT} min-h-20`} maxLength={4000} value={notaCurenta} onChange={(e) => setNota(e.target.value)} />
        </Camp>
        {nota !== null && nota !== (a.nota ?? '') && (
          <Buton varianta="primar" onClick={() => void trimite(`${URL_ADMIN}/aplicatii/${a.id}`, { nota }).then(() => setNota(null))}>
            Salvează nota
          </Buton>
        )}
        {greseala && <Mesaj ton="eroare">{greseala}</Mesaj>}
      </div>

      <div className="space-y-2">
        <h4 className="hud text-gold">Materii</h4>
        {a.stare === 'acceptat' ? (
          <p className="text-xs text-ink-muted">Planificarea repartizează singură tutorii acceptați pe materiile alese. Bifează „Sigur ține tutoriatul” doar ca să-l impui.</p>
        ) : (
          <p className="text-xs text-ink-muted">Tutorul intră în repartiție după acceptare.</p>
        )}
        <ul className="space-y-2">
          {a.materii.map((m) => (
            <RandMaterie key={m.id_pozitie} m={m} a={a} trimite={trimite} />
          ))}
        </ul>
      </div>

      {a.raspunsuri.length > 0 && (
        <div className="space-y-2">
          <h4 className="hud text-gold">Răspunsuri</h4>
          {a.raspunsuri.map((r) => (
            <div key={r.intrebare} className="text-sm">
              <div className="text-xs font-semibold text-ink-muted">{r.intrebare}</div>
              <div className="whitespace-pre-wrap text-ink">{Array.isArray(r.raspuns) ? r.raspuns.join(', ') : r.raspuns}</div>
            </div>
          ))}
        </div>
      )}
      <div className="space-y-2">
        <h4 className="hud text-gold">Disponibilitate</h4>
        <GrilaDisponibilitate zile={ZILE} sloturi={ORE} valoare={a.disponibilitate} onChange={() => undefined} dezactivat />
      </div>
    </div>
  )
}
