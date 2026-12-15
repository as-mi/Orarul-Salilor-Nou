import { useState, type FormEvent } from 'react'
import { ChevronIcon, UploadIcon } from '../../components/icons'
import {
  anUniversitarAl,
  api,
  dataOraRo,
  useApi,
  type Istoric,
  type Perioade,
  type Previzualizare,
  type Problema,
  type RezultatImport,
} from '../api'
import { AdminPage, Buton, Camp, Cifra, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { VersiuniPerioada } from './VersiuniPerioada'

const NIVELURI: Record<string, string> = {
  specializare: 'specializări',
  serie: 'serii',
  grupa: 'grupe',
  semigrupa: 'semigrupe',
  optional: 'pachete',
}

/* Încărcare orar: fișier → verificare (nu scrie nimic) → aplicare (înlocuiește semestrul). */
export function IncarcareView() {
  const [an, setAn] = useState(anUniversitarAl())
  const [semestru, setSemestru] = useState('1')
  const [fisier, setFisier] = useState<File | null>(null)
  const [prev, setPrev] = useState<Previzualizare | null>(null)
  const [rezultat, setRezultat] = useState<RezultatImport | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState<'verifica' | 'aplica' | null>(null)
  const [confirmat, setConfirmat] = useState(false)
  const [extinsa, setExtinsa] = useState<number | null>(null)
  const perioade = useApi<Perioade>('/api/admin/perioade')
  const istoric = useApi<Istoric>('/api/admin/incarcare/istoric')

  const date = () => {
    const d = new FormData()
    d.set('an', an.trim())
    d.set('semestru', semestru)
    if (fisier) d.set('fisier', fisier)
    return d
  }

  // orice schimbare a formularului invalidează verificarea anterioară
  const reseteaza = () => {
    setPrev(null)
    setRezultat(null)
    setEroare(null)
    setConfirmat(false)
  }

  const verifica = async (e: FormEvent) => {
    e.preventDefault()
    if (!fisier) return
    reseteaza()
    setLucreaza('verifica')
    try {
      setPrev(await api.form<Previzualizare>('/api/admin/incarcare/previzualizare', date()))
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setLucreaza(null)
    }
  }

  const aplicaImport = async () => {
    setLucreaza('aplica')
    setEroare(null)
    try {
      setRezultat(await api.form<RezultatImport>('/api/admin/incarcare/aplica', date()))
      setPrev(null)
      setConfirmat(false)
      perioade.reincarca()
      istoric.reincarca()
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setLucreaza(null)
    }
  }

  const faImplicita = async (id: number) => {
    try {
      perioade.setData(await api.post<Perioade>(`/api/admin/perioade/${id}/implicita`))
    } catch (err) {
      setEroare((err as Error).message)
    }
  }

  const deInlocuit = prev?.inlocuieste.ore_existente ?? 0

  return (
    <AdminPage
      titlu="Încărcare orar"
      descriere="Încarcă orarul unui semestru dintr-un fișier CSV. Întâi îl verifici (nu se schimbă nimic), apoi îl aplici: orele semestrului ales sunt înlocuite cu cele din fișier."
    >
      <Sectiune
        titlu="1 · Fișierul"
        actiuni={
          <a
            href="/api/admin/incarcare/sablon"
            className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-gold"
          >
            Descarcă un șablon CSV
          </a>
        }
      >
        <form onSubmit={verifica} className="grid gap-4 md:grid-cols-[10rem_10rem_1fr_auto] md:items-end">
          <Camp eticheta="An universitar">
            <input
              className={INPUT}
              value={an}
              onChange={(e) => {
                setAn(e.target.value)
                reseteaza()
              }}
              pattern="\d{4}-\d{4}"
              placeholder="2026-2027"
              required
            />
          </Camp>
          <Camp eticheta="Semestru">
            <select
              className={INPUT}
              value={semestru}
              onChange={(e) => {
                setSemestru(e.target.value)
                reseteaza()
              }}
            >
              <option value="1">Semestrul 1</option>
              <option value="2">Semestrul 2</option>
            </select>
          </Camp>
          <Camp
            eticheta="Fișier CSV"
            ajutor={fisier ? `${fisier.name} · ${(fisier.size / 1024).toFixed(0)} KB` : 'UTF-8, separat prin virgulă sau punct și virgulă'}
          >
            <input
              type="file"
              accept=".csv,text/csv"
              required
              onChange={(e) => {
                setFisier(e.target.files?.[0] ?? null)
                reseteaza()
              }}
              className={`${INPUT} file:mr-3 file:border-0 file:bg-surface-2 file:px-3 file:py-1 file:font-sans file:text-sm file:text-ink`}
            />
          </Camp>
          <Buton type="submit" varianta="primar" disabled={!fisier || lucreaza !== null}>
            <UploadIcon className="h-4 w-4" />
            {lucreaza === 'verifica' ? 'Se verifică…' : 'Verifică fișierul'}
          </Buton>
        </form>

        <details className="mt-5 text-sm text-ink-muted">
          <summary className="cursor-pointer text-ink hover:text-gold">Formatul fișierului</summary>
          <div className="mt-3 space-y-2">
            <p>
              Un rând pe activitate, exact cum apare pe pagina formațiunii. Coloane obligatorii:{' '}
              <code className="font-mono text-accent">formatiune, zi, ore, materie</code>. Opționale:{' '}
              <code className="font-mono text-accent">profesor, tip, frecventa, saptamani, semigrupa, sala, tinte</code>.
            </p>
            <ul className="list-inside list-disc space-y-1">
              <li>
                <b className="text-ink">formatiune</b>: „INFO Grupa 144”, „INFO Master 410 (SAL - …)” sau numele unui pachet („Optionale an
                II - INFO”). Din număr se deduc anul, seria și grupa.
              </li>
              <li>
                <b className="text-ink">ore</b>: „10-12” sau „10:00-11:50”. <b className="text-ink">frecventa</b>: SI, SP sau gol
                (săptămânal). <b className="text-ink">semigrupa</b>: Gr_1 … Gr_4.
              </li>
              <li>
                <b className="text-ink">tinte</b> (pachete): cine vede pachetul, separat prin „;”, de exemplu „INFO an 2”, „seria 14”,
                „144”, „INFO master an 1”. Lipsă: se deduc din titlu, unde se poate.
              </li>
            </ul>
          </div>
        </details>
      </Sectiune>

      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {rezultat && (
        <Mesaj ton="ok">
          Import aplicat: {rezultat.rezultat.ore_inserate} ore (înlocuite {rezultat.rezultat.ore_sterse}), {rezultat.rezultat.legaturi}{' '}
          legături, {rezultat.rezultat.noduri_create} formațiuni noi, {rezultat.rezultat.profesori_noi} profesori,{' '}
          {rezultat.rezultat.sali_noi} săli și {rezultat.rezultat.materii_noi} materii noi.
        </Mesaj>
      )}

      {prev && (
        <Sectiune titlu={`2 · Verificare · ${prev.fisier}`}>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            <Cifra eticheta="rânduri citite" valoare={prev.randuri} />
            <Cifra eticheta="activități (unice)" valoare={prev.activitati} />
            <Cifra eticheta="legături ORA_GRUPA" valoare={prev.legaturi} />
            <Cifra eticheta="erori" valoare={prev.total_erori} ton={prev.total_erori ? 'eroare' : 'ok'} />
            <Cifra eticheta="avertismente" valoare={prev.total_avertismente} ton={prev.total_avertismente ? 'avertisment' : 'ok'} />
          </div>

          <p className="mt-4 text-sm text-ink-muted">
            Arbore:{' '}
            {Object.entries(prev.arbore)
              .map(([k, v]) => `${v} ${NIVELURI[k] ?? k}`)
              .join(' · ')}
            . Noi: {prev.noi.profesori.length} profesori, {prev.noi.sali.length} săli, {prev.noi.materii.length} materii.
          </p>

          {prev.total_erori > 0 && (
            <div className="mt-5">
              <Mesaj ton="eroare">
                Fișierul are {prev.total_erori} {prev.total_erori === 1 ? 'eroare' : 'erori'}. Corectează-le și verifică din nou; până
                atunci importul nu se poate aplica.
              </Mesaj>
              <ListaProbleme probleme={prev.erori} total={prev.total_erori} ton="eroare" />
            </div>
          )}

          {prev.total_avertismente > 0 && (
            <details className="mt-5" open={prev.total_erori === 0}>
              <summary className="cursor-pointer text-sm text-gold">
                {prev.total_avertismente} avertismente (importul se poate aplica)
              </summary>
              <ListaProbleme probleme={prev.avertismente} total={prev.total_avertismente} ton="avertisment" />
            </details>
          )}

          <details className="mt-5">
            <summary className="cursor-pointer text-sm text-ink hover:text-gold">
              Formațiunile recunoscute ({prev.formatiuni.length})
            </summary>
            <div className="mt-3 max-h-96 overflow-auto">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-surface text-xs text-ink-muted">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Din fișier</th>
                    <th className="py-2 pr-3 font-semibold">Loc în ierarhie</th>
                    <th className="py-2 pr-3 text-right font-semibold">Rânduri</th>
                  </tr>
                </thead>
                <tbody>
                  {prev.formatiuni.map((f) => (
                    <tr key={f.nume} className="border-t border-line/60 align-top">
                      <td className="py-1.5 pr-3 text-ink">{f.nume}</td>
                      <td className="py-1.5 pr-3 text-ink-muted">
                        {f.nivel === 'optional' ? (
                          f.tinte.length ? (
                            <>pachet → {f.tinte.map((t) => t.split(' › ').slice(-1)[0]).join(', ')}</>
                          ) : (
                            <span className="text-gold">pachet fără ținte</span>
                          )
                        ) : (
                          f.cale
                        )}
                      </td>
                      <td className="py-1.5 pr-3 text-right font-mono text-base">{f.randuri}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>

          {prev.valid && (
            <div className="mt-6 space-y-4 border-t-[3px] border-dotted border-line pt-5">
              {deInlocuit > 0 && (
                <label className="flex items-start gap-3 text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={confirmat}
                    onChange={(e) => setConfirmat(e.target.checked)}
                    className="mt-0.5 h-5 w-5 shrink-0 accent-[var(--color-gold)]"
                  />
                  <span>
                    Înțeleg că cele <b>{deInlocuit}</b> ore existente din {prev.an}, semestrul {prev.semestru} vor fi înlocuite cu cele{' '}
                    {prev.activitati} din fișier.
                  </span>
                </label>
              )}
              <Buton varianta="primar" onClick={aplicaImport} disabled={lucreaza !== null || (deInlocuit > 0 && !confirmat)}>
                {lucreaza === 'aplica' ? 'Se aplică…' : `Aplică importul în ${prev.an} · sem. ${prev.semestru}`}
              </Buton>
            </div>
          )}
        </Sectiune>
      )}

      <Sectiune titlu="Perioade publicate">
        {perioade.eroare && <Mesaj ton="eroare">{perioade.eroare}</Mesaj>}
        {!perioade.data ? (
          <SeIncarca />
        ) : perioade.data.perioade.length === 0 ? (
          <p className="text-sm text-ink-muted">Niciun orar încărcat încă.</p>
        ) : (
          <>
            <p className="mb-3 text-sm text-ink-muted">
              Perioada implicită e cea afișată prima pe site. Fără una aleasă, se folosește cea mai recentă care are ore. Deschide un semestru ca să-i vezi versiunile (fiecare import aplicat), să descarci, să compari sau să restaurezi una mai veche.
            </p>
            <ul className="space-y-2">
              {perioade.data.perioade.map((p) => (
                <li key={p.id} className="bg-surface-2">
                  <div className="flex flex-wrap items-center gap-3 px-3 py-2">
                    <button
                      type="button"
                      onClick={() => setExtinsa(extinsa === p.id ? null : p.id)}
                      aria-expanded={extinsa === p.id}
                      className="flex min-h-11 items-center gap-3 text-left hover:text-accent"
                      title={extinsa === p.id ? 'Ascunde versiunile' : 'Vezi versiunile încărcate'}
                    >
                      <ChevronIcon
                        className={`h-3.5 w-3.5 shrink-0 text-ink-muted transition-transform ${extinsa === p.id ? 'rotate-90' : ''}`}
                      />
                      <span className="font-mono text-lg text-ink">
                        {p.an} · sem. {p.semestru}
                      </span>
                      <span className="text-sm text-ink-muted">{p.ore} ore</span>
                    </button>
                    {p.id === perioade.data?.efectiva && <Insigna ton="ok">{p.implicita ? 'implicită' : 'afișată (automat)'}</Insigna>}
                    {!p.implicita && (
                      <Buton className="ml-auto" onClick={() => faImplicita(p.id)}>
                        Fă implicită
                      </Buton>
                    )}
                  </div>
                  {extinsa === p.id && (
                    <div className="border-t-2 border-line px-3 pb-3 pt-3">
                      <VersiuniPerioada
                        key={`${p.ore}-${istoric.data?.[0]?.ingestat_la ?? ''}`}
                        id={p.id}
                        onSchimbat={() => {
                          perioade.reincarca()
                          istoric.reincarca()
                        }}
                      />
                    </div>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </Sectiune>

      <Sectiune titlu="Ultimele importuri">
        {!istoric.data ? (
          <SeIncarca />
        ) : istoric.data.length === 0 ? (
          <p className="text-sm text-ink-muted">Niciun import încă.</p>
        ) : (
          <ul className="space-y-1.5 text-sm">
            {istoric.data.map((s) => (
              <li key={`${s.an}-${s.semestru}-${s.fel}`} className="flex flex-wrap gap-x-3">
                <span className="font-mono text-base text-ink">
                  {s.an} · sem. {s.semestru}
                </span>
                <span className="text-ink-muted">{s.ingestat_la ? dataOraRo(s.ingestat_la) : '-'}</span>
                <span className="min-w-0 break-all font-mono text-base text-ink-muted">{s.sursa}</span>
              </li>
            ))}
          </ul>
        )}
      </Sectiune>
    </AdminPage>
  )
}

export function ListaProbleme({ probleme, total, ton }: { probleme: Problema[]; total: number; ton: 'eroare' | 'avertisment' }) {
  return (
    <div className="mt-3 max-h-80 overflow-auto">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-surface text-xs text-ink-muted">
          <tr>
            <th className="w-16 py-2 pr-3 font-semibold">Linia</th>
            <th className="w-28 py-2 pr-3 font-semibold">Coloana</th>
            <th className="py-2 font-semibold">Problema</th>
          </tr>
        </thead>
        <tbody>
          {probleme.map((p, i) => (
            <tr key={i} className="border-t border-line/60 align-top">
              <td className={`py-1.5 pr-3 font-mono text-base ${ton === 'eroare' ? 'text-coral' : 'text-gold'}`}>{p.linie ?? '-'}</td>
              <td className="py-1.5 pr-3 font-mono text-base text-ink-muted">{p.coloana ?? '-'}</td>
              <td className="py-1.5 text-ink">{p.mesaj}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {total > probleme.length && (
        <p className="mt-2 text-xs text-ink-muted">… și încă {total - probleme.length}. Corectează-le pe acestea și verifică din nou.</p>
      )}
    </div>
  )
}
