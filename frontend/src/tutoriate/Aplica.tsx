import { useEffect, useState } from 'react'
import { api, useApi } from '../lib/http'
import { linkRuta } from '../lib/ruta'
import { Buton, Mesaj, Pagina, SeIncarca, Sectiune } from '../components/ui'
import { GrilaDisponibilitate } from './GrilaDisponibilitate'
import { IntrebariFormular, lipsa } from './IntrebariFormular'
import { ContactTutor, lipsaContact, type Contact } from './ContactTutor'
import { Materii, notaValida, type Alese } from './Materii'
import { Engleza } from './Engleza'
import { STARI_APLICATIE, URL_PUBLIC, type AplicatieMea, type Certificat, type Formular, type Raspunsuri, type SlotDisponibilitate } from './api'

/* /tutoriate/aplica: înscrierea ca tutore. Cere cont și grupă salvată în „Orarul meu”; cât
   recrutarea e deschisă, aplicația se poate modifica (o nouă trimitere o actualizează). */

export function Aplica() {
  const { data, setData, eroare } = useApi<Formular>(`${URL_PUBLIC}/aplica`)
  const [raspunsuri, setRaspunsuri] = useState<Raspunsuri>({})
  const [alese, setAlese] = useState<Alese>({})
  const [sloturi, setSloturi] = useState<SlotDisponibilitate[]>([])
  const [contact, setContact] = useState<Contact>({ telefon: '', email: '', ore: '', prieteni: ['', ''] })
  const [predaEngleza, setPredaEngleza] = useState(false)
  const [mesaj, setMesaj] = useState<{ ton: 'ok' | 'eroare'; text: string } | null>(null)
  const [trimite, setTrimite] = useState(false)

  useEffect(() => {
    const a = data?.aplicatie
    if (!a) {
      if (data?.email_cont) setContact((c) => (c.email ? c : { ...c, email: data.email_cont ?? '' }))
      return
    }
    setRaspunsuri(a.raspunsuri)
    setAlese(
      Object.fromEntries(
        a.materii.map((m) => [m.id_pozitie, { nota: m.nota_obtinuta?.toString() ?? '', tip_sala: m.tip_sala ?? '' }]),
      ),
    )
    setSloturi(a.disponibilitate)
    setPredaEngleza(a.preda_engleza)
    setContact({
      telefon: a.telefon ?? '',
      email: a.email_contact ?? data?.email_cont ?? '',
      ore: a.ore_practica?.toString() ?? '',
      prieteni: [a.prieteni[0] ?? '', a.prieteni[1] ?? ''],
    })
  }, [data?.aplicatie, data?.email_cont])

  if (eroare) return <Pagina titlu="Aplică pentru tutoriat"><Mesaj ton="eroare">{eroare}</Mesaj></Pagina>
  if (!data) return <Pagina titlu="Aplică pentru tutoriat"><SeIncarca /></Pagina>

  const neCompletate = lipsa(data.intrebari, raspunsuri)
  const areEngleza = data.pozitii.some((p) => p.in_engleza)
  const pozitii = data.pozitii.filter((p) => predaEngleza || !p.in_engleza)
  const ids = Object.keys(alese).map(Number).filter((id) => pozitii.some((p) => p.id === id))
  const faraNotaSauSala = pozitii.filter((p) => ids.includes(p.id) && (!notaValida(alese[p.id].nota) || !alese[p.id].tip_sala))
  const contactLipsa = lipsaContact(contact)
  const faraCertificat = predaEngleza && !data.certificat
  const poateTrimite =
    data.deschis && ids.length > 0 && neCompletate.length === 0 && faraNotaSauSala.length === 0 && contactLipsa.length === 0 && !faraCertificat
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
        })),
        disponibilitate: sloturi,
        telefon: contact.telefon.trim(),
        email_contact: contact.email.trim(),
        ore_practica: Number(contact.ore),
        prieteni: contact.prieteni.map((p) => p.trim()).filter(Boolean),
        preda_engleza: predaEngleza,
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
          {data.motiv?.includes('Orarul meu') && (
            <a href={linkRuta('orarul-meu')} className="font-semibold text-accent underline">
              Deschide „Orarul meu”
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
          {data.intrebari.length > 0 && (
            <Sectiune titlu="Despre tine">
              <IntrebariFormular intrebari={data.intrebari} raspunsuri={raspunsuri} onChange={setRaspunsuri} dezactivat={!data.deschis} />
            </Sectiune>
          )}
          <Sectiune titlu="Date de contact și practică">
            <ContactTutor valoare={contact} onChange={setContact} dezactivat={!data.deschis} />
          </Sectiune>
          {areEngleza && (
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
              {faraNotaSauSala.length > 0 && (
                <p className="text-sm text-ink-muted">Scrie nota (1–10) și alege sala pentru {faraNotaSauSala.map((p) => p.materie).join(', ')}.</p>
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
