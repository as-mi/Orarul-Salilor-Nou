import { useState } from 'react'
import { api } from '../api'
import { Buton, Camp, INPUT, Mesaj, Sectiune } from '../ui'
import { URL_ADMIN, type BilantStergere, type Campanie } from '../../tutoriate/api'

/* Ștergerea campaniei (#56): întâi bilanțul a ce se pierde, apoi confirmarea. O campanie cu
   aplicații sau tutoriate publicate cere, în plus, anul universitar tastat de mână. */

const randuri = (b: BilantStergere): [number, string, string][] => [
  [b.nr_pozitii, 'poziție deschisă', 'poziții deschise'],
  [b.nr_intrebari, 'întrebare din formular', 'întrebări din formular'],
  [b.nr_aplicatii, 'aplicație (cu răspunsurile, disponibilitatea și certificatul)', 'aplicații (cu răspunsurile, disponibilitatea și certificatele)'],
  [b.nr_tutoriate, 'tutoriat publicat (cu tutorii, excepțiile și anunțurile lui)', 'tutoriate publicate (cu tutorii, excepțiile și anunțurile lor)'],
  [b.nr_rulari, 'rulare a planificării', 'rulări ale planificării'],
]

export function StergeCampania({ campanie, onSters }: { campanie: Campanie; onSters: () => void }) {
  const [bilant, setBilant] = useState<BilantStergere | null>(null)
  const [tastat, setTastat] = useState('')
  const [eroare, setEroare] = useState<string | null>(null)
  const [trimite, setTrimite] = useState(false)
  const nume = `${campanie.an_univ}, semestrul ${campanie.semestru}`

  const ruleaza = async (fn: () => Promise<void>) => {
    setTrimite(true)
    try {
      await fn()
      setEroare(null)
    } catch (e) {
      setEroare((e as Error).message)
    } finally {
      setTrimite(false)
    }
  }
  const pregateste = () => ruleaza(async () => setBilant(await api.get<BilantStergere>(`${URL_ADMIN}/campanie/${campanie.id}/stergere`)))
  const sterge = () =>
    ruleaza(async () => {
      await api.del(`${URL_ADMIN}/campanie/${campanie.id}`)
      onSters()
    })

  const pierdute = bilant ? randuri(bilant).filter(([n]) => n > 0) : []
  const confirmat = !bilant?.pierde_date || tastat.trim() === campanie.an_univ

  return (
    <Sectiune titlu="Ștergerea campaniei">
      <div className="space-y-3">
        {!bilant ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="flex-1 text-sm text-ink-muted">Șterge definitiv campania {nume} și tot ce ține de ea. Înainte vezi ce se pierde.</p>
            <Buton varianta="pericol" disabled={trimite} onClick={() => void pregateste()}>
              Șterge campania…
            </Buton>
          </div>
        ) : (
          <>
            <Mesaj ton={bilant.pierde_date ? 'avertisment' : 'info'}>
              {pierdute.length === 0 ? (
                `Campania ${nume} e goală: nu se pierde nimic în afară de ea.`
              ) : (
                <>
                  Se șterg definitiv, odată cu campania {nume}:
                  <ul className="mt-1 list-disc pl-5">
                    {pierdute.map(([n, unu, mai]) => (
                      <li key={mai}>{n === 1 ? `o ${unu}` : `${n} ${mai}`}</li>
                    ))}
                  </ul>
                  {bilant.pierde_date && ' Tutorii și studenții nu le mai văd, iar ștergerea nu se poate anula.'}
                </>
              )}
            </Mesaj>
            {bilant.pierde_date && (
              <div className="w-80 max-w-full">
                <Camp eticheta={`Scrie ${campanie.an_univ} ca să confirmi`}>
                  <input className={INPUT} value={tastat} onChange={(e) => setTastat(e.target.value)} autoComplete="off" />
                </Camp>
              </div>
            )}
            <div className="flex flex-wrap gap-2">
              <Buton varianta="pericol" disabled={trimite || !confirmat} onClick={() => void sterge()}>
                Șterge definitiv
              </Buton>
              <Buton
                onClick={() => {
                  setBilant(null)
                  setTastat('')
                }}
              >
                Renunță
              </Buton>
            </div>
          </>
        )}
        {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      </div>
    </Sectiune>
  )
}
