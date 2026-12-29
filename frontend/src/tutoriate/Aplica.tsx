import { useEffect, useRef, useState } from 'react'
import { api, useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { Buton, Camp, INPUT, Mesaj, Pagina, SeIncarca, Sectiune } from '../components/ui'
import { GrilaDisponibilitate } from './GrilaDisponibilitate'
import { IntrebariFormular, lipsa } from './IntrebariFormular'
import { ContactTutor, lipsaContact, type Contact } from './ContactTutor'
import { MESAJ_NOTA, Materii, completa, notaValida, type Alese } from './Materii'
import { Engleza } from './Engleza'
import { STARI_APLICATIE, URL_PUBLIC, type AplicatieMea, type Certificat, type Formular, type Raspunsuri, type SlotDisponibilitate } from './api'

/* /tutoriate/aplica: înscrierea ca tutore. Cere cont și grupa (propusă cea din „Orarul meu”);
   materiile eligibile și orele ocupate țin de grupa aleasă. Cât recrutarea e deschisă,
   aplicația se poate modifica (o nouă trimitere o actualizează). */

export function Aplica() {
  const [idGrupa, setIdGrupa] = useState<number | null>(null)
  const { data, setData, eroare } = useApi<Formular>(`${URL_PUBLIC}/aplica${idGrupa ? `?id_grupa=${idGrupa}` : ''}`)
  const incarcat = useRef(false)
  const [raspunsuri, setRaspunsuri] = useState<Raspunsuri>({})
  const [alese, setAlese] = useState<Alese>({})
  const [sloturi, setSloturi] = useState<SlotDisponibilitate[]>([])
  const [contact, setContact] = useState<Contact>({ telefon: '', email: '', ore: '', prieteni: ['', ''] })
  const [predaEngleza, setPredaEngleza] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [trimite, setTrimite] = useState(false)

  useEffect(() => {
    // o singură dată: schimbarea grupei reîncarcă formularul, dar nu șterge ce ai completat
    if (!data || incarcat.current) return
    incarcat.current = true
    if (data.id_grupa) setIdGrupa(data.id_grupa)
    const a = data.aplicatie
    if (!a) return
    setRaspunsuri(a.raspunsuri)
    setAlese(
      Object.fromEntries(
        a.materii.map((m) => [m.id_pozitie, { nota: m.nota_obtinuta?.toString() ?? '', tip_sala: m.tip_sala ?? '', profesor: m.profesor ?? '' }]),
      ),
    )
    setSloturi(a.disponibilitate)
    setPredaEngleza(a.preda_engleza)
    setContact({
      telefon: a.telefon ?? '',
      email: a.email_contact ?? '',
      ore: a.ore_practica?.toString() ?? '',
      prieteni: [a.prieteni[0] ?? '', a.prieteni[1] ?? ''],
    })
  }, [data])

  if (eroare) return <Pagina titlu="Aplică pentru tutoriat"><Mesaj ton="eroare">{eroare}</Mesaj></Pagina>
  if (!data) return <Pagina titlu="Aplică pentru tutoriat"><SeIncarca /></Pagina>

  const neCompletate = lipsa(data.intrebari, raspunsuri)
  const pozitii = data.pozitii
  const ids = Object.keys(alese).map(Number).filter((id) => pozitii.some((p) => p.id === id))
  const noteGresite = pozitii.filter((p) => ids.includes(p.id) && alese[p.id].nota !== '' && !notaValida(alese[p.id].nota))
  const incomplete = pozitii.filter((p) => ids.includes(p.id) && !completa(alese[p.id]))
  const contactLipsa = lipsaContact(contact, data?.ore_practica_necesare ?? 90)
  const engleza = data.intreaba_engleza && predaEngleza
  const faraCertificat = engleza && !data.certificat
  const poateTrimite =
    data.deschis && !data.motiv_grupa && ids.length > 0 && neCompletate.length === 0 && incomplete.length === 0 && contactLipsa.length === 0 && !faraCertificat
  const peCertificat = (c: Certificat) => setData({ ...data, certificat: c })

  const trimiteAplicatia = async () => {
    setTrimite(true)
    try {
      const a = await api.post<AplicatieMea>(`${URL_PUBLIC}/aplica`, {
        raspunsuri,
        materii: ids.map((id) => ({
          id_pozitie: id,
          nota: Number(alese[id].nota),
          tip_sala: alese[id].tip_sala,
          profesor: alese[id].profesor.trim(),
        })),
        id_grupa: data.id_grupa,
        disponibilitate: sloturi,
        telefon: contact.telefon.trim(),
        email_contact: contact.email.trim() || null,
        ore_practica: Number(contact.ore),
        prieteni: contact.prieteni.map((p) => p.trim()).filter(Boolean),
        preda_engleza: engleza,
      })
      setData({ ...data, aplicatie: a })
      setMesaj({ ton: 'ok', text: data.aplicatie ? 'Aplicația ta a fost actualizată.' : 'Aplicația ta a fost trimisă. Mulțumim!' })
    } catch (e) {
      setMesaj({ ton: 'eroare', text: (e as Error).message })
    } finally {
      setTrimite(false)
    }
  }

  return (
    <Pagina
      eticheta={<a href={linkRuta('tutoriate')} className="hover:text-ink">← Tutoriate</a>}
      titlu="Aplică pentru tutoriat"
      descriere={
        data.campanie &&
        `Tutoriatele ASMI, ${data.campanie.an_univ}, semestrul ${data.campanie.semestru}: ține un tutoriat săptămânal pentru studenții din anii mai mici.`
      }
    >
      {!data.deschis && (
        <Mesaj ton="info">
          {data.motiv}{' '}
          {data.motiv?.includes('Conectează-te') && (
            <a href="/auth/login" className="font-semibold text-accent underline">
              Conectează-te
            </a>
          )}
        </Mesaj>
      )}
      {data.aplicatie && (
        <Mesaj ton="ok">
          Ai aplicat deja ({STARI_APLICATIE[data.aplicatie.stare].toLowerCase()}).{' '}
          {data.deschis ? 'Poți modifica aplicația cât recrutarea e deschisă.' : ''}
        </Mesaj>
      )}
      {data.campanie && (data.deschis || data.aplicatie) && (
        <>
          <Sectiune titlu="Grupa ta">
            <div className="max-w-xs">
              <Camp eticheta="Grupa" ajutor="Materiile la care poți ține tutoriat și orele tale ocupate țin de grupa aleasă.">
                <select
                  className={INPUT}
                  required
                  disabled={!data.deschis}
                  value={data.id_grupa ?? ''}
                  onChange={(e) => setIdGrupa(Number(e.target.value) || null)}
                >
                  <option value="">alege…</option>
                  {data.grupe.map((g) => (
                    <option key={g.id} value={g.id}>
                      {g.nume}
                    </option>
                  ))}
                </select>
              </Camp>
            </div>
            {data.motiv_grupa && <p className="mt-2 text-sm text-ink-muted">{data.motiv_grupa}</p>}
          </Sectiune>
          {data.intrebari.length > 0 && (
            <Sectiune titlu="Despre tine">
              <IntrebariFormular intrebari={data.intrebari} raspunsuri={raspunsuri} onChange={setRaspunsuri} dezactivat={!data.deschis} />
            </Sectiune>
          )}
          <Sectiune titlu="Date de contact și practică">
            <ContactTutor
              valoare={contact}
              onChange={setContact}
              dezactivat={!data.deschis}
              emailCont={data.email_cont}
              oreNecesare={data.ore_practica_necesare}
            />
          </Sectiune>
          {data.intreaba_engleza && (
            <Sectiune titlu="Tutoriate în engleză">
              <Engleza preda={predaEngleza} onPreda={setPredaEngleza} certificat={data.certificat} onCertificat={peCertificat} dezactivat={!data.deschis} />
            </Sectiune>
          )}
          <Sectiune titlu="La ce materie/materii vrei să susții tutoriat?">
            <Materii pozitii={pozitii} alese={alese} onChange={setAlese} dezactivat={!data.deschis} />
          </Sectiune>
          <Sectiune titlu="Disponibilitatea ta">
            <p className="mb-3 text-sm text-ink-muted">
              Marchează orele în care nu poți sau nu ai prefera să ții tutoriatul. Restul sunt considerate libere.
            </p>
            <GrilaDisponibilitate zile={data.zile} sloturi={data.sloturi} valoare={sloturi} onChange={setSloturi} ocupate={data.ocupate} dezactivat={!data.deschis} />
          </Sectiune>
          {data.deschis && (
            <div className="space-y-3">
              {neCompletate.length > 0 && (
                <p className="text-sm text-ink-muted">Completează: {neCompletate.map((q) => `„${q.text}”`).join(', ')}.</p>
              )}
              {ids.length === 0 && <p className="text-sm text-ink-muted">Alege cel puțin o materie.</p>}
              {noteGresite.length > 0 && (
                <p className="text-sm text-coral">
                  {MESAJ_NOTA} Verifică nota la {noteGresite.map((p) => p.materie).join(', ')}.
                </p>
              )}
              {incomplete.length > noteGresite.length && (
                <p className="text-sm text-ink-muted">
                  Completează nota, sala și profesorul pentru {incomplete.filter((p) => !noteGresite.includes(p)).map((p) => p.materie).join(', ')}.
                </p>
              )}
              {contactLipsa.length > 0 && <p className="text-sm text-ink-muted">Completează corect: {contactLipsa.join(', ')}.</p>}
              {faraCertificat && <p className="text-sm text-ink-muted">Încarcă certificatul de engleză (nivel cel puțin B2).</p>}
              {mesaj && <Mesaj ton={mesaj.ton}>{mesaj.text}</Mesaj>}
              <Buton varianta="primar" disabled={!poateTrimite || trimite} onClick={() => void trimiteAplicatia()}>
                {data.aplicatie ? 'Actualizează aplicația' : 'Trimite aplicația'}
              </Buton>
            </div>
          )}
        </>
      )}
    </Pagina>
  )
}
