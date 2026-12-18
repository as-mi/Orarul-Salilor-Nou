import { useState, type FormEvent } from 'react'
import { ApiError, api, useApi } from '../../lib/http'
import { AdminPage, Buton, Camp, INPUT, Mesaj, SeIncarca } from '../ui'
import { CATEGORII, azi, lunaCurenta, type Categorie, type Eveniment, type Luna, type TipLoc } from '../../calendar/api'
import { NavLuna } from '../../calendar/CalendarView'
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
}

const goala = (zi: string): Forma => ({
  id: null, titlu: '', descriere: '', categorie: 'activitate', toata_ziua: false,
  zi_inceput: zi, ora_inceput: '18:00', zi_sfarsit: zi, ora_sfarsit: '20:00',
  felLoc: 'nimic', loc: '', link_loc: '', link: '', id_sala: '', public: true, publicuri: [],
})

const dinEveniment = (e: Eveniment): Forma => ({
  id: Number(e.id), titlu: e.titlu, descriere: e.descriere ?? '', categorie: e.categorie, toata_ziua: e.toata_ziua,
  zi_inceput: e.inceput.slice(0, 10), ora_inceput: e.inceput.slice(11, 16),
  zi_sfarsit: e.sfarsit.slice(0, 10), ora_sfarsit: e.sfarsit.slice(11, 16),
  felLoc: e.sala ? 'sala' : (e.tip_loc ?? (e.loc ? 'extern' : 'nimic')), loc: e.loc ?? '', link_loc: e.link_loc ?? '',
  link: e.link ?? '', id_sala: e.sala ? String(e.sala.id) : '',
  public: e.public, publicuri: e.publicuri.map(({ tip, valoare }) => ({ tip, valoare })),
})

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
      {!data ? <SeIncarca /> : <GrilaLuna luna={data} onZi={(zi) => setForma(goala(zi))} onEveniment={(e) => (e.rezervare ? setRezervare(e) : setForma(dinEveniment(e)))} />}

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
            actiuni={<p className="text-xs text-ink-muted">E o rezervare de sală: o modifici din panoul „Săli și rezervări”.</p>}
          />
        )}
      </Fereastra>
    </AdminPage>
  )
}

/* „Adaugă eveniment” din calendarul public, pentru cine are permisiunea `evenimente` (CDDD):
   același formular ca în panou, pe ziua aleasă. Opțiunile se cer doar când se deschide. */
export function EvenimentNou({ zi, onInchide, onSalvat }: { zi: string | null; onInchide: () => void; onSalvat: () => void }) {
  const optiuni = useApi<Optiuni>(zi ? '/api/admin/calendar/optiuni' : null)
  return (
    <Fereastra lata titlu="Eveniment nou" deschisa={zi !== null} onInchide={onInchide}>
      {zi && optiuni.eroare && <Mesaj ton="eroare">{optiuni.eroare}</Mesaj>}
      {zi && !optiuni.data && !optiuni.eroare && <SeIncarca />}
      {zi && optiuni.data && <FormularEveniment key={zi} initiala={goala(zi)} o={optiuni.data} onGata={onSalvat} />}
    </Fereastra>
  )
}

function FormularEveniment({ initiala, o, onGata }: { initiala: Forma; o: Optiuni; onGata: () => void }) {
  const [f, setF] = useState(initiala)
  const [eroare, setEroare] = useState<string | null>(null)
  const [conflict, setConflict] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState(false)
  const set = <K extends keyof Forma>(k: K, v: Forma[K]) => setF((x) => ({ ...x, [k]: v }))

  const trimite = async (forteaza = false) => {
    setLucreaza(true)
    setEroare(null)
    const body = {
      titlu: f.titlu,
      descriere: f.descriere || null,
      categorie: f.categorie,
      toata_ziua: f.toata_ziua,
      inceput: `${f.zi_inceput}T${f.toata_ziua ? '00:00' : f.ora_inceput}`,
      sfarsit: `${f.zi_sfarsit}T${f.toata_ziua ? '23:59' : f.ora_sfarsit}`,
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
        <input className={INPUT} value={f.titlu} onChange={(e) => set('titlu', e.target.value)} required maxLength={160} autoFocus />
      </Camp>

      <div className={grilaDoua}>
        <Camp eticheta="Categorie">
          <select className={INPUT} value={f.categorie} onChange={(e) => set('categorie', e.target.value as Categorie)}>
            {Object.entries(CATEGORII).filter(([k]) => k !== 'rezervare').map(([k, c]) => (
              <option key={k} value={k}>
                {c.titlu}
              </option>
            ))}
          </select>
        </Camp>
        <label className="flex items-center gap-2 self-end pb-3 text-sm text-ink">
          <input type="checkbox" className={radio} checked={f.toata_ziua} onChange={(e) => set('toata_ziua', e.target.checked)} />
          Toată ziua
        </label>
      </div>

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
