import { Camp, INPUT } from '../components/ui'

/* Datele de contact (telefon și email), orele de practică de care mai are nevoie și, opțional,
   unul sau doi prieteni cu care ar vrea să țină tutoriatul. */

export type Contact = { telefon: string; email: string; ore: string; prieteni: [string, string] }

export const RE_TELEFON = /^\+?[0-9][0-9 .-]{7,18}[0-9]$/
export const RE_EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

/* Câmpurile obligatorii necompletate sau greșite, pentru mesajul de sub formular. */
export function lipsaContact(c: Contact): string[] {
  const lipsa: string[] = []
  if (!RE_TELEFON.test(c.telefon.trim())) lipsa.push('telefonul')
  if (!RE_EMAIL.test(c.email.trim())) lipsa.push('emailul de contact')
  if (c.ore.trim() === '' || !Number.isInteger(Number(c.ore)) || Number(c.ore) < 0) lipsa.push('orele de practică')
  if (c.prieteni.some((p) => p.trim() !== '' && !RE_EMAIL.test(p.trim()))) lipsa.push('emailurile prietenilor')
  return lipsa
}

export function ContactTutor({ valoare, onChange, dezactivat }: { valoare: Contact; onChange: (c: Contact) => void; dezactivat?: boolean }) {
  const schimba = (v: Partial<Contact>) => onChange({ ...valoare, ...v })
  const prieten = (i: 0 | 1, e: string) => schimba({ prieteni: i === 0 ? [e, valoare.prieteni[1]] : [valoare.prieteni[0], e] })
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Camp eticheta="Telefon">
          <input type="tel" autoComplete="tel" required className={INPUT} placeholder="07xx xxx xxx" maxLength={20} disabled={dezactivat} value={valoare.telefon} onChange={(e) => schimba({ telefon: e.target.value })} />
        </Camp>
        <Camp eticheta="Email de contact">
          <input type="email" autoComplete="email" required className={INPUT} maxLength={180} disabled={dezactivat} value={valoare.email} onChange={(e) => schimba({ email: e.target.value })} />
        </Camp>
        <Camp eticheta="Ore de practică de care mai ai nevoie" ajutor="0 dacă nu mai ai nevoie.">
          <input type="number" inputMode="numeric" min={0} max={1000} step={1} required className={INPUT} disabled={dezactivat} value={valoare.ore} onChange={(e) => schimba({ ore: e.target.value })} />
        </Camp>
      </div>
      <fieldset className="space-y-2">
        <legend className="mb-1 text-xs font-semibold text-ink">Vrei să ții tutoriatul cu unul sau doi prieteni? (opțional)</legend>
        <p className="text-xs text-ink-muted">
          Scrie emailul lor (cel cu care aplică și ei). Încercăm să vă punem împreună, dar întâi ne asigurăm că toți studenții pot ajunge la un tutoriat.
        </p>
        <div className="grid gap-3 md:grid-cols-2">
          {([0, 1] as const).map((i) => (
            <label key={i} className="block">
              <span className="sr-only">Emailul prietenului {i + 1}</span>
              <input type="email" className={INPUT} placeholder={`prieten ${i + 1} (email)`} maxLength={180} disabled={dezactivat} value={valoare.prieteni[i]} onChange={(e) => prieten(i, e.target.value)} />
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  )
}
