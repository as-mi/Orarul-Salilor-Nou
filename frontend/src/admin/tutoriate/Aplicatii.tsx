import { useState } from 'react'
import { dataOraRo, useApi } from '../api'
import { Buton, Camp, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import {
  STARI_APLICATIE, STARI_DEROGARE, URL_ADMIN, type AplicatieRezumat, type PaginaAplicatii, type Pozitii, type StareAplicatie,
} from '../../tutoriate/api'
import { DetaliuAplicatie } from './DetaliuAplicatie'

/* Aplicațiile tutorilor: filtre (materie, stare, eligibilitate), căutare după nume, paginare.
   Pe desktop un tabel, pe telefon carduri; „Detalii” deschide răspunsurile și disponibilitatea. */

export const TON_STARE: Record<StareAplicatie, 'info' | 'ok' | 'avertisment' | 'eroare'> = {
  in_asteptare: 'avertisment',
  acceptat: 'ok',
  asteptare: 'info',
  respins: 'eroare',
}

function Materii({ a }: { a: AplicatieRezumat }) {
  return (
    <span className="flex flex-wrap gap-1">
      {a.materii.map((m) => (
        <Insigna key={m.id_pozitie} ton={m.alocat ? 'ok' : m.stare_derogare === 'ceruta' ? 'avertisment' : 'info'}>
          {m.materie}
          {m.stare_derogare && <span className="sr-only"> ({STARI_DEROGARE[m.stare_derogare]})</span>}
          {m.stare_derogare === 'ceruta' && ' *'}
        </Insigna>
      ))}
    </span>
  )
}

export function Aplicatii({ cid, onSchimbat }: { cid: number; onSchimbat: () => void }) {
  const [filtre, setFiltre] = useState({ pozitie: '', stare: '', eligibil: '', q: '' })
  const [pagina, setPagina] = useState(1)
  const [deschisa, setDeschisa] = useState<number | null>(null)
  const { data: pozitii } = useApi<Pozitii>(`${URL_ADMIN}/campanie/${cid}/pozitii`)

  const q = new URLSearchParams({ pagina: String(pagina) })
  Object.entries(filtre).forEach(([k, v]) => v.trim() && q.set(k, v.trim()))
  const { data, eroare, reincarca } = useApi<PaginaAplicatii>(`${URL_ADMIN}/campanie/${cid}/aplicatii?${q}`)

  const pune = (k: keyof typeof filtre, v: string) => {
    setFiltre({ ...filtre, [k]: v })
    setPagina(1)
  }
  const schimbat = () => {
    reincarca()
    onSchimbat()
  }
  const pagini = data ? Math.max(1, Math.ceil(data.total / data.pe_pagina)) : 1
  const comuta = (id: number) => setDeschisa(deschisa === id ? null : id)

  return (
    <Sectiune titlu={`Aplicații${data ? ` · ${data.total}` : ''}`}>
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Camp eticheta="Caută după nume">
            <input className={INPUT} value={filtre.q} placeholder="nume sau email…" onChange={(e) => pune('q', e.target.value)} />
          </Camp>
          <Camp eticheta="Materia">
            <select className={INPUT} value={filtre.pozitie} onChange={(e) => pune('pozitie', e.target.value)}>
              <option value="">toate</option>
              {pozitii?.pozitii.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.materie} ({p.specializare} {p.an_studiu})
                </option>
              ))}
            </select>
          </Camp>
          <Camp eticheta="Starea">
            <select className={INPUT} value={filtre.stare} onChange={(e) => pune('stare', e.target.value)}>
              <option value="">toate</option>
              {Object.entries(STARI_APLICATIE).map(([k, t]) => (
                <option key={k} value={k}>
                  {t}
                </option>
              ))}
            </select>
          </Camp>
          <Camp eticheta="Eligibilitate">
            <select className={INPUT} value={filtre.eligibil} onChange={(e) => pune('eligibil', e.target.value)}>
              <option value="">oricare</option>
              <option value="da">eligibil</option>
              <option value="nu">neeligibil</option>
              <option value="derogare">derogare cerută</option>
            </select>
          </Camp>
        </div>
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        {!data ? (
          <SeIncarca />
        ) : data.aplicatii.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio aplicație nu se potrivește.</p>
        ) : (
          <>
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left text-sm">
                <thead className="text-xs text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3">Nume</th>
                    <th className="py-2 pr-3">Grupa</th>
                    <th className="py-2 pr-3">Materii</th>
                    <th className="py-2 pr-3">Disponibilitate</th>
                    <th className="py-2 pr-3">Starea</th>
                    <th className="py-2" />
                  </tr>
                </thead>
                <tbody>
                  {data.aplicatii.map((a) => (
                    <FragmentRand key={a.id} a={a} cid={cid} deschis={deschisa === a.id} onComuta={() => comuta(a.id)} onSchimbat={schimbat} />
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="space-y-3 md:hidden">
              {data.aplicatii.map((a) => (
                <li key={a.id} className="space-y-2 bg-surface-2 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="font-semibold text-ink">{a.nume}</div>
                      <div className="text-xs text-ink-muted">
                        {a.grupa ?? 'fără grupă'} · {a.nr_nu_pot} „Nu pot”, {a.nr_nu_prefer} „Nu prefer”
                      </div>
                    </div>
                    <Insigna ton={TON_STARE[a.stare]}>{STARI_APLICATIE[a.stare]}</Insigna>
                  </div>
                  <Materii a={a} />
                  <Buton aria-expanded={deschisa === a.id} onClick={() => comuta(a.id)}>
                    {deschisa === a.id ? 'Ascunde' : 'Detalii'}
                  </Buton>
                  {deschisa === a.id && <DetaliuAplicatie id={a.id} cid={cid} onSchimbat={schimbat} />}
                </li>
              ))}
            </ul>
            {pagini > 1 && (
              <div className="flex flex-wrap items-center gap-3">
                <Buton disabled={pagina <= 1} onClick={() => setPagina(pagina - 1)}>
                  ← Înapoi
                </Buton>
                <span className="font-mono text-sm text-ink-muted">
                  pagina {pagina} din {pagini}
                </span>
                <Buton disabled={pagina >= pagini} onClick={() => setPagina(pagina + 1)}>
                  Înainte →
                </Buton>
              </div>
            )}
          </>
        )}
      </div>
    </Sectiune>
  )
}

function FragmentRand({ a, cid, deschis, onComuta, onSchimbat: schimba }: { a: AplicatieRezumat; cid: number; deschis: boolean; onComuta: () => void; onSchimbat: () => void }) {
  return (
    <>
      <tr className="border-t-2 border-line align-top">
        <td className="py-2 pr-3">
          <div className="text-ink">{a.nume}</div>
          <div className="text-xs text-ink-muted">{dataOraRo(a.modificat_la)}</div>
        </td>
        <td className="py-2 pr-3 text-ink-muted">{a.grupa ?? '—'}</td>
        <td className="py-2 pr-3">
          <Materii a={a} />
        </td>
        <td className="py-2 pr-3 text-xs text-ink-muted">
          {a.nr_nu_pot} „Nu pot” · {a.nr_nu_prefer} „Nu prefer”
        </td>
        <td className="py-2 pr-3">
          <Insigna ton={TON_STARE[a.stare]}>{STARI_APLICATIE[a.stare]}</Insigna>
        </td>
        <td className="py-2 text-right">
          <Buton aria-expanded={deschis} onClick={onComuta}>
            {deschis ? 'Ascunde' : 'Detalii'}
          </Buton>
        </td>
      </tr>
      {deschis && (
        <tr>
          <td colSpan={6} className="pb-4">
            <DetaliuAplicatie id={a.id} cid={cid} onSchimbat={schimba} />
          </td>
        </tr>
      )}
    </>
  )
}
