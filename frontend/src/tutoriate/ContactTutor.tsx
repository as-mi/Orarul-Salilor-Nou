import { Camp, EroareCamp, INPUT } from '../components/ui'
import { eroareCamp, type Atingere } from './validare'

/* Datele de contact (telefon; emailul contului, care nu se schimbă, și opțional cel instituțional),
   orele de practică de care mai are nevoie și, opțional, unul sau doi prieteni cu care ar vrea să
   țină tutoriatul. Aceleași validări ca în API (#48); fiecare câmp își arată eroarea sub el după ce
   e părăsit (#60). */

export type Contact = { telefon: string; email: string; ore: string; prieteni: [string, string] }

export const RE_EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/
/** Românesc (07xx…, 02x…/03x…, cu 0, +40 sau 0040) sau internațional (+ și prefixul țării). */
const RE_TELEFON = /^(?:(?:\+40|0040|0)[237]\d{8}|\+(?!40)[1-9]\d{7,13})$/
export const telefonValid = (t: string) => RE_TELEFON.test(t.replace(/[ .\-()]/g, ''))
export const DOMENIU_INSTITUTIONAL = 's.unibuc.ro'
const RE_INSTITUTIONAL = /^[^@\s]+@s\.unibuc\.ro$/i

type CampContact = 'telefon' | 'email' | 'ore' | 'prieten-0' | 'prieten-1'

/* Eroarea fiecărui câmp de contact (doar cele greșite sau obligatorii și goale). */
export function eroriContact(c: Contact, oreMaxime: number): Partial<Record<CampContact, string>> {
  const telefon = c.telefon.trim()
  const email = c.email.trim()
  const ore = Number(c.ore)
  const prieten = (p: string) => (p.trim() !== '' && !RE_EMAIL.test(p.trim()) ? 'Email invalid.' : undefined)
  const erori: Partial<Record<CampContact, string | undefined>> = {
    telefon: telefon === '' ? 'Scrie numărul de telefon.' : telefonValid(telefon) ? undefined : 'Telefon invalid: 07xx xxx xxx sau cu prefixul țării (+40 …).',
    email: email !== '' && !RE_INSTITUTIONAL.test(email) ? `Doar adrese @${DOMENIU_INSTITUTIONAL}.` : undefined,
    ore:
      c.ore.trim() === ''
        ? `Scrie câte ore de practică mai ai de făcut (0–${oreMaxime}).`
        : Number.isInteger(ore) && ore >= 0 && ore <= oreMaxime
          ? undefined
          : `Orele de practică sunt un număr întreg între 0 și ${oreMaxime}.`,
    'prieten-0': prieten(c.prieteni[0]),
    'prieten-1': prieten(c.prieteni[1]),
  }
  return Object.fromEntries(Object.entries(erori).filter(([, v]) => v !== undefined)) as Partial<Record<CampContact, string>>
}

type Props = { valoare: Contact; onChange: (c: Contact) => void; dezactivat?: boolean; emailCont: string | null; oreMaxime: number; validare?: Atingere }

export function ContactTutor({ valoare, onChange, dezactivat, emailCont, oreMaxime, validare }: Props) {
  const erori = eroriContact(valoare, oreMaxime)
  const eroare = (c: CampContact) => eroareCamp(validare, c, erori[c] ?? null)
  const schimba = (v: Partial<Contact>) => onChange({ ...valoare, ...v })
  const prieten = (i: 0 | 1, e: string) => schimba({ prieteni: i === 0 ? [e, valoare.prieteni[1]] : [valoare.prieteni[0], e] })
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-2">
        <Camp eticheta="Email de contact" ajutor="Emailul contului cu care ești conectat; nu se schimbă de aici.">
          <div className="flex min-h-11 items-center break-all px-1 text-sm text-ink" aria-readonly="true">
            {emailCont ?? '—'}
          </div>
        </Camp>
        <Camp eticheta="Email instituțional (opțional)" ajutor={`Doar adrese @${DOMENIU_INSTITUTIONAL}.`} eroare={eroare('email')}>
          <input
            type="email"
            className={INPUT}
            placeholder={`prenume.nume@${DOMENIU_INSTITUTIONAL}`}
            maxLength={180}
            disabled={dezactivat}
            value={valoare.email}
            onChange={(e) => schimba({ email: e.target.value })}
            onBlur={() => validare?.atinge('email')}
          />
        </Camp>
        <Camp eticheta="Telefon" ajutor="07xx xxx xxx sau cu prefixul țării (+40 …)." eroare={eroare('telefon')}>
          <input
            type="tel"
            autoComplete="tel"
            required
            className={INPUT}
            placeholder="07xx xxx xxx"
            maxLength={20}
            disabled={dezactivat}
            value={valoare.telefon}
            onChange={(e) => schimba({ telefon: e.target.value })}
            onBlur={() => validare?.atinge('telefon')}
          />
        </Camp>
        <Camp
          eticheta="Ore de practică de care mai ai nevoie"
          ajutor={`Scrie câte ore de practică mai ai de făcut: între 0 (dacă ai terminat) și ${oreMaxime}, maximul la specializarea și anul tău. Contează la repartizare.`}
          eroare={eroare('ore')}
        >
          <input
            type="number"
            inputMode="numeric"
            min={0}
            max={oreMaxime}
            step={1}
            required
            className={INPUT}
            disabled={dezactivat}
            value={valoare.ore}
            onChange={(e) => schimba({ ore: e.target.value })}
            onBlur={() => validare?.atinge('ore')}
          />
        </Camp>
      </div>
      <fieldset className="space-y-2">
        <legend className="mb-1 text-xs font-semibold text-ink">Vrei să ții tutoriatul cu unul sau doi prieteni? (opțional)</legend>
        <p className="text-xs text-ink-muted">
          Scrie emailul lor (cel cu care aplică și ei). Încercăm să vă punem împreună, dar întâi ne asigurăm că toți studenții pot ajunge la un tutoriat.
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          {([0, 1] as const).map((i) => {
            const mesaj = eroare(`prieten-${i}`)
            return (
              <div key={i} className="min-w-0">
                <label className="block">
                  <span className="sr-only">Emailul prietenului {i + 1}</span>
                  <input
                    type="email"
                    className={INPUT}
                    placeholder={`prieten ${i + 1} (email)`}
                    maxLength={180}
                    disabled={dezactivat}
                    value={valoare.prieteni[i]}
                    aria-invalid={!!mesaj}
                    aria-describedby={mesaj ? `prieten-${i}-eroare` : undefined}
                    onChange={(e) => prieten(i, e.target.value)}
                    onBlur={() => validare?.atinge(`prieten-${i}`)}
                  />
                </label>
                {mesaj && <EroareCamp id={`prieten-${i}-eroare`}>{mesaj}</EroareCamp>}
              </div>
            )
          })}
        </div>
      </fieldset>
    </div>
  )
}
