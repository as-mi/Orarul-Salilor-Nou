import { useEffect, useState } from 'react'
import { CheckIcon } from '../../components/icons'
import {
  anUniversitarAl,
  api,
  dataOraRo,
  useApi,
  type CitireWeb,
  type CoadaCitire,
  type LinkuriFmi,
  type Previzualizare,
  type RandCitit,
  type RezultatImport,
} from '../api'
import { ListaProbleme } from '../incarcare/IncarcareView'
import { AdminPage, Buton, Camp, Cifra, INPUT, Insigna, Mesaj, SeIncarca, Sectiune } from '../ui'
import { MemorieCorecturi } from './MemorieCorecturi'
import { JurnalCitire, ProgresCitire } from './ProgresCitire'

const STARI: Record<CitireWeb['stare'], { text: string; ton: 'info' | 'ok' | 'eroare' | 'avertisment' }> = {
  asteapta: { text: 'în așteptare', ton: 'info' },
  ruleaza: { text: 'rulează', ton: 'avertisment' },
  gata: { text: 'gata', ton: 'ok' },
  esuat: { text: 'eșuată', ton: 'eroare' },
}

const CAMPURI: (keyof RandCitit & string)[] = ['zi', 'ore', 'materie', 'profesor', 'tip', 'sala', 'semigrupa', 'frecventa', 'saptamani', 'sectiune']
/* un tutoriat are doar materie și sală; titlul paginii (seria) se poate corecta */
const CAMPURI_TUTORIAT: (keyof RandCitit & string)[] = ['formatiune', 'zi', 'ore', 'materie', 'sala']

/* Citire de pe site: linkurile FMI → citire (OCR, în serviciul cititor) → verificare → import.
   Nimic nu pornește singur: fiecare pas îl declanșează adminul. */
export function CitireWebView() {
  const [an, setAn] = useState(anUniversitarAl())
  const [semestru, setSemestru] = useState('1')
  const [urlGrupe, setUrlGrupe] = useState('')
  const [urlProfesori, setUrlProfesori] = useState('')
  const [urlTutoriate, setUrlTutoriate] = useState('')
  const [linkuri, setLinkuri] = useState<LinkuriFmi | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState<string | null>(null)
  const [aleasa, setAleasa] = useState<number | null>(null)
  const istoric = useApi<CitireWeb[]>('/api/admin/citire-web')

  const citire = istoric.data?.find((c) => c.id === aleasa) ?? istoric.data?.[0] ?? null
  const inCurs = istoric.data?.some((c) => c.stare === 'asteapta' || c.stare === 'ruleaza') ?? false

  // cât timp o citire așteaptă sau rulează, starea se cere din nou la 2 s după ce a sosit
  // răspunsul anterior: cu un interval fix, un server lent (> 2 s) ar avea fiecare răspuns
  // anulat de cererea următoare, iar progresul n-ar mai apărea deloc
  const { reincarca, seIncarca } = istoric
  useEffect(() => {
    if (!inCurs || seIncarca) return
    const t = setTimeout(reincarca, 2000)
    return () => clearTimeout(t)
  }, [inCurs, seIncarca, reincarca])

  const cautaLinkuri = async () => {
    setEroare(null)
    setLucreaza('linkuri')
    try {
      const l = await api.get<LinkuriFmi>('/api/admin/citire-web/linkuri')
      setLinkuri(l)
      const s = l.semestre.find((x) => x.semestru === l.semestru_curent) ?? l.semestre[0]
      if (s) alegeSemestrul(s)
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setLucreaza(null)
    }
  }

  const alegeSemestrul = (s: LinkuriFmi['semestre'][number]) => {
    setSemestru(String(s.semestru))
    setUrlGrupe(s.grupe?.url ?? '')
    setUrlProfesori(s.profesori?.url ?? '')
  }

  const porneste = async () => {
    setEroare(null)
    setLucreaza('porneste')
    try {
      const c = await api.post<CitireWeb>('/api/admin/citire-web', {
        an: an.trim(),
        semestru: Number(semestru),
        url_grupe: urlGrupe.trim(),
        url_profesori: urlProfesori.trim(),
        url_tutoriate: urlTutoriate.trim() || null,
      })
      setAleasa(c.id)
      istoric.reincarca()
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setLucreaza(null)
    }
  }

  return (
    <AdminPage
      titlu="Citire de pe site"
      descriere="Citește orarul publicat pe site-ul FMI: alegi linkurile, aplicația capturează PDF-ul din Drive și îl citește (câteva minute), verifici activitățile nesigure, apoi îl imporți ca pe un CSV. Nu se verifică nimic automat."
    >
      <Sectiune
        titlu="1 · Linkurile"
        actiuni={
          <Buton onClick={cautaLinkuri} disabled={lucreaza !== null}>
            {lucreaza === 'linkuri' ? 'Se caută…' : 'Caută pe site-ul FMI'}
          </Buton>
        }
      >
        {linkuri && (
          <div className="mb-4 space-y-2">
            {linkuri.semestre.length === 0 && <p className="text-sm text-ink-muted">Nu am găsit niciun orar pe pagină.</p>}
            <div className="flex flex-wrap gap-2">
              {linkuri.semestre.map((s) => (
                <Buton
                  key={s.semestru}
                  varianta={String(s.semestru) === semestru && urlGrupe === (s.grupe?.url ?? '') ? 'primar' : 'secundar'}
                  onClick={() => alegeSemestrul(s)}
                >
                  Semestrul {s.semestru}
                  {s.grupe?.actualizat && <span className="font-normal">· actualizat {dataOraRo(s.grupe.actualizat)}</span>}
                </Buton>
              ))}
            </div>
            {linkuri.avertismente.map((a) => (
              <p key={a} className="text-sm text-gold">
                {a}
              </p>
            ))}
          </div>
        )}
        <div className="grid gap-4 md:grid-cols-[10rem_10rem_1fr_1fr_1fr]">
          <Camp eticheta="An universitar">
            <input className={INPUT} value={an} onChange={(e) => setAn(e.target.value)} placeholder="2026-2027" />
          </Camp>
          <Camp eticheta="Semestru">
            <select className={INPUT} value={semestru} onChange={(e) => setSemestru(e.target.value)}>
              <option value="1">Semestrul 1</option>
              <option value="2">Semestrul 2</option>
            </select>
          </Camp>
          <Camp eticheta="Orarul grupelor" ajutor="bit.ly sau Google Drive">
            <input className={INPUT} value={urlGrupe} onChange={(e) => setUrlGrupe(e.target.value)} placeholder="https://bit.ly/…" />
          </Camp>
          <Camp eticheta="Orarul profesorilor" ajutor="pentru verificare și nume întregi">
            <input
              className={INPUT}
              value={urlProfesori}
              onChange={(e) => setUrlProfesori(e.target.value)}
              placeholder="https://bit.ly/…"
            />
          </Camp>
          <Camp eticheta="Orarul tutoriatelor" ajutor="opțional; ședințele trec prin verificare">
            <input
              className={INPUT}
              value={urlTutoriate}
              onChange={(e) => setUrlTutoriate(e.target.value)}
              placeholder="https://bit.ly/…"
            />
          </Camp>
        </div>
        <div className="mt-4">
          <Buton varianta="primar" onClick={porneste} disabled={lucreaza !== null || inCurs || !urlGrupe || !urlProfesori}>
            {lucreaza === 'porneste' ? 'Se pornește…' : inCurs ? 'O citire e deja în curs' : 'Citește orarul'}
          </Buton>
        </div>
      </Sectiune>

      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}

      <Sectiune titlu="2 · Citiri">
        {istoric.eroare && <Mesaj ton="eroare">{istoric.eroare}</Mesaj>}
        {!istoric.data ? (
          <SeIncarca />
        ) : istoric.data.length === 0 ? (
          <p className="text-sm text-ink-muted">Nicio citire încă.</p>
        ) : (
          <ul className="space-y-2">
            {istoric.data.map((c) => (
              <li key={c.id}>
                <button
                  type="button"
                  onClick={() => setAleasa(c.id)}
                  className={`flex w-full flex-wrap items-center gap-3 px-3 py-2 text-left ${
                    c.id === citire?.id ? 'bg-surface-2 text-ink' : 'text-ink-muted hover:bg-surface-2'
                  }`}
                >
                  <span className="font-mono text-lg">
                    #{c.id} · {c.an} · sem. {c.semestru}
                  </span>
                  <Insigna ton={STARI[c.stare].ton}>{STARI[c.stare].text}</Insigna>
                  <span className="text-sm">{dataOraRo(c.creat_la)}</span>
                  {c.stare === 'gata' && (
                    <span className="text-sm">
                      {c.randuri} activități · {c.de_verificat} de verificat
                    </span>
                  )}
                  {c.stare === 'ruleaza' && c.etapa !== null && (
                    <span className="font-mono text-sm">
                      etapa {c.etapa}/{c.etape.length}
                      {c.total !== null && ` · ${c.pas ?? 0}/${c.total}`}
                    </span>
                  )}
                  {(c.stare === 'asteapta' || c.stare === 'ruleaza') && c.progres && (
                    <span className="min-w-0 flex-1 truncate text-sm">{c.progres}</span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </Sectiune>

      {citire && <DetaliiCitire key={citire.id} citire={citire} onSchimbat={istoric.reincarca} />}
      <MemorieCorecturi />
    </AdminPage>
  )
}

function DetaliiCitire({ citire, onSchimbat }: { citire: CitireWeb; onSchimbat: () => void }) {
  const baza = `/api/admin/citire-web/${citire.id}`
  const gata = citire.stare === 'gata'
  const coada = useApi<CoadaCitire>(gata ? `${baza}/coada` : null)
  const [prev, setPrev] = useState<Previzualizare | null>(null)
  const [rezultat, setRezultat] = useState<RezultatImport | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [lucreaza, setLucreaza] = useState<string | null>(null)
  const [confirmat, setConfirmat] = useState(false)

  const actiune = async (nume: string, f: () => Promise<void>) => {
    setEroare(null)
    setLucreaza(nume)
    try {
      await f()
    } catch (err) {
      setEroare((err as Error).message)
    } finally {
      setLucreaza(null)
    }
  }

  const dupaCorectura = () => {
    setPrev(null)
    setConfirmat(false)
    coada.reincarca()
    onSchimbat()
  }

  const confirmaToate = () =>
    actiune('toate', async () => {
      await api.post(`${baza}/confirma-toate`)
      dupaCorectura()
    })

  const verifica = () => actiune('verifica', async () => setPrev(await api.post<Previzualizare>(`${baza}/previzualizare`)))

  const aplica = () =>
    actiune('aplica', async () => {
      setRezultat(await api.post<RezultatImport>(`${baza}/aplica`))
      setPrev(null)
    })

  if (citire.stare === 'asteapta' || citire.stare === 'ruleaza') return <ProgresCitire citire={citire} />
  if (citire.stare === 'esuat') {
    return (
      <Sectiune titlu={`Citirea #${citire.id}`}>
        <Mesaj ton="eroare">Citirea a eșuat: {citire.eroare}</Mesaj>
        <JurnalCitire id={citire.id} durata={citire.durata_s} />
      </Sectiune>
    )
  }

  const nrCoada = coada.data?.pagini.reduce((n, p) => n + p.randuri.length, 0) ?? 0
  const deInlocuit = prev?.inlocuieste.ore_existente ?? 0

  return (
    <>
      <Sectiune
        titlu={`3 · Verificare · citirea #${citire.id}`}
        actiuni={
          <a href={`${baza}/export.csv`} className="text-sm text-accent underline decoration-dotted underline-offset-4 hover:text-gold">
            Descarcă CSV
          </a>
        }
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Cifra eticheta="activități citite" valoare={citire.randuri} />
          <Cifra eticheta="de verificat" valoare={citire.de_verificat} ton={citire.de_verificat ? 'avertisment' : 'ok'} />
          <Cifra eticheta="omise" valoare={citire.omise} />
          <Cifra eticheta="pagini cu probleme" valoare={coada.data?.pagini.length ?? '…'} />
        </div>
        {citire.raport.length > 0 && (
          <ul className="mt-4 list-inside list-disc space-y-1 text-sm text-ink-muted">
            {citire.raport.slice(0, 12).map((r, i) => (
              <li key={i}>{r}</li>
            ))}
          </ul>
        )}
        <JurnalCitire id={citire.id} durata={citire.durata_s} />
        {eroare && (
          <div className="mt-4">
            <Mesaj ton="eroare">{eroare}</Mesaj>
          </div>
        )}
        {!coada.data ? (
          <SeIncarca />
        ) : nrCoada === 0 ? (
          <p className="mt-4 text-sm text-ink-muted">Nimic de verificat: toate activitățile sunt sigure, confirmate sau omise.</p>
        ) : (
          <div className="mt-5 space-y-6">
            <div className="flex flex-wrap items-center gap-3">
              <p className="text-sm text-ink-muted">
                {nrCoada} activități sub pragul de încredere ({Math.round(coada.data.prag * 100)}%) sau cu câmpuri nesigure.
                Corectează, confirmă sau omite fiecare.
              </p>
              <Buton className="ml-auto" onClick={confirmaToate} disabled={lucreaza !== null}>
                <CheckIcon className="h-4 w-4" />
                {lucreaza === 'toate' ? 'Se confirmă…' : 'Confirmă toate'}
              </Buton>
            </div>
            {(['orar', 'tutoriat'] as const).map((fel) => {
              const pagini = coada.data!.pagini.filter((p) => p.fel === fel)
              if (pagini.length === 0) return null
              return (
                <div key={fel} className="space-y-6">
                  {fel === 'tutoriat' && (
                    <h3 className="border-t-[3px] border-dotted border-line pt-5 text-lg font-semibold text-ink">
                      Tutoriate
                      <span className="ml-2 text-sm font-normal text-ink-muted">
                        formațiunea e titlul paginii, ex. „Tutoriat (INFO seriile 13, 14)”
                      </span>
                    </h3>
                  )}
                  {pagini.map((p) => (
                    <div key={p.pagina}>
                      <h3 className="hud mb-2 text-gold">{p.formatiune}</h3>
                      <ul className="space-y-3">
                        {p.randuri.map((r) => (
                          <RandDeVerificat key={r.id} baza={baza} rand={r} onGata={dupaCorectura} />
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )
            })}
          </div>
        )}
      </Sectiune>

      <Sectiune titlu="4 · Import">
        {rezultat ? (
          <>
            <Mesaj ton="ok">
              Import aplicat: {rezultat.rezultat.ore_inserate} ore (înlocuite {rezultat.rezultat.ore_sterse}),{' '}
              {rezultat.rezultat.noduri_create} formațiuni noi, {rezultat.rezultat.profesori_noi} profesori,{' '}
              {rezultat.rezultat.sali_noi} săli și {rezultat.rezultat.materii_noi} materii noi.
              {rezultat.locuri && rezultat.locuri.completate > 0 && (
                <> Locurile a {rezultat.locuri.completate} săli completate din tabelul sălilor.</>
              )}
              {rezultat.tutoriate_aplicate != null && <> {rezultat.tutoriate_aplicate} tutoriate publicate.</>}
              {rezultat.invatate != null && rezultat.invatate > 0 && (
                <> Memoria corecturilor a reținut {rezultat.invatate} corecturi pentru citirile următoare.</>
              )}
            </Mesaj>
            {rezultat.eroare_extra && <Mesaj ton="eroare">{rezultat.eroare_extra}</Mesaj>}
          </>
        ) : (
          <>
            <Buton onClick={verifica} disabled={lucreaza !== null}>
              {lucreaza === 'verifica' ? 'Se verifică…' : 'Verifică importul'}
            </Buton>
            {prev && (
              <div className="mt-5 space-y-4">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                  <Cifra eticheta="rânduri" valoare={prev.randuri} />
                  <Cifra eticheta="activități (unice)" valoare={prev.activitati} />
                  <Cifra eticheta="erori" valoare={prev.total_erori} ton={prev.total_erori ? 'eroare' : 'ok'} />
                  <Cifra eticheta="avertismente" valoare={prev.total_avertismente} ton={prev.total_avertismente ? 'avertisment' : 'ok'} />
                </div>
                {(prev.tutoriate || prev.sali_tabel !== undefined) && (
                  <ul className="list-inside list-disc space-y-1 text-sm text-ink-muted">
                    {prev.sali_tabel !== undefined && (
                      <li>
                        {prev.sali_tabel
                          ? `tabelul sălilor: ${prev.sali_tabel} săli, cu locurile lor`
                          : 'tabelul sălilor nu a fost găsit; locurile sălilor rămân cum sunt'}
                      </li>
                    )}
                    {prev.tutoriate && <li>{prev.tutoriate.de_aplicat} tutoriate de publicat (le înlocuiesc pe cele din citirea anterioară)</li>}
                    {prev.tutoriate?.avertismente.map((a, i) => (
                      <li key={`${i}-${a}`} className="text-gold">
                        {a}
                      </li>
                    ))}
                  </ul>
                )}
                {prev.total_erori > 0 && (
                  <>
                    <Mesaj ton="eroare">Corectează erorile în coada de mai sus (sau în CSV) și verifică din nou.</Mesaj>
                    <ListaProbleme probleme={prev.erori} total={prev.total_erori} ton="eroare" />
                  </>
                )}
                {prev.total_avertismente > 0 && (
                  <details open={prev.total_erori === 0}>
                    <summary className="cursor-pointer text-sm text-gold">{prev.total_avertismente} avertismente</summary>
                    <ListaProbleme probleme={prev.avertismente} total={prev.total_avertismente} ton="avertisment" />
                  </details>
                )}
                {prev.valid && (
                  <div className="space-y-4 border-t-[3px] border-dotted border-line pt-5">
                    {deInlocuit > 0 && (
                      <label className="flex items-start gap-3 text-sm text-ink">
                        <input
                          type="checkbox"
                          checked={confirmat}
                          onChange={(e) => setConfirmat(e.target.checked)}
                          className="mt-0.5 h-5 w-5 shrink-0 accent-[var(--color-gold)]"
                        />
                        <span>
                          Înțeleg că cele <b>{deInlocuit}</b> ore existente din {prev.an}, semestrul {prev.semestru} vor fi
                          înlocuite cu cele {prev.activitati} citite.
                        </span>
                      </label>
                    )}
                    <Buton varianta="primar" onClick={aplica} disabled={lucreaza !== null || (deInlocuit > 0 && !confirmat)}>
                      {lucreaza === 'aplica' ? 'Se aplică…' : `Aplică importul în ${prev.an} · sem. ${prev.semestru}`}
                    </Buton>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </Sectiune>
    </>
  )
}

function RandDeVerificat({ baza, rand, onGata }: { baza: string; rand: RandCitit; onGata: () => void }) {
  const CAMPURI_RAND = rand.fel === 'tutoriat' ? CAMPURI_TUTORIAT : CAMPURI
  const [valori, setValori] = useState<Record<string, string>>(() =>
    Object.fromEntries(CAMPURI_RAND.map((c) => [c, String(rand[c] ?? '')])),
  )
  const [eroare, setEroare] = useState<string | null>(null)
  const [trimite, setTrimite] = useState(false)

  const salveaza = async (extra: { omis?: boolean }) => {
    setTrimite(true)
    setEroare(null)
    try {
      const schimbate = Object.fromEntries(CAMPURI_RAND.filter((c) => valori[c] !== String(rand[c] ?? '')).map((c) => [c, valori[c]]))
      await api.put(`${baza}/rand/${rand.id}`, { ...schimbate, ...(extra.omis ? { omis: true } : { confirmat: true }) })
      onGata()
    } catch (err) {
      setEroare((err as Error).message)
      setTrimite(false)
    }
  }

  return (
    <li className="pixel-frame-flat grid gap-3 bg-canvas p-3 lg:grid-cols-[minmax(0,18rem)_1fr]">
      <div className="space-y-2">
        <img
          src={`${baza}/decupaj/${rand.id}`}
          alt={`Celula din orar: ${rand.zi} ${rand.ore}`}
          className="max-h-48 w-full bg-white object-contain"
          loading="lazy"
        />
        <p className="text-xs text-ink-muted">
          încredere {Math.round(rand.incredere * 100)}%
          {rand.nesigure.length > 0 && <> · nesigur: {rand.nesigure.join(', ')}</>}
        </p>
        {rand.invatate.length > 0 && (
          <p className="text-xs text-accent">◆ din corecturile anterioare: {rand.invatate.join(', ')}</p>
        )}
      </div>
      <div className="space-y-3">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {CAMPURI_RAND.map((c) => (
            <Camp key={c} eticheta={c}>
              <input
                className={`${INPUT} ${
                  rand.nesigure.includes(c) || (c === 'materie' && !valori[c])
                    ? 'border-gold'
                    : rand.invatate.includes(c)
                      ? 'border-accent'
                      : ''
                }`}
                title={rand.invatate.includes(c) ? 'Completat din corecturile de la importurile trecute' : undefined}
                value={valori[c]}
                onChange={(e) => setValori({ ...valori, [c]: e.target.value })}
              />
            </Camp>
          ))}
        </div>
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
        <div className="flex flex-wrap gap-2">
          <Buton varianta="primar" onClick={() => salveaza({})} disabled={trimite || !valori.materie?.trim()}>
            <CheckIcon className="h-4 w-4" />
            Confirmă
          </Buton>
          <Buton varianta="pericol" onClick={() => salveaza({ omis: true })} disabled={trimite}>
            Omite
          </Buton>
        </div>
      </div>
    </li>
  )
}
