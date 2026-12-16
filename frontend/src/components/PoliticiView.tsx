import type { ReactNode } from 'react'
import { linkRuta } from '../lib/ruta'
import { Pagina } from './ui'

/* Politicile din footer: confidențialitate, cookies, date personale. Portate din aplicația veche
   și puse la zi cu ce face aplicația nouă (cookie-urile, localStorage, sesizările). */

export type Politica = 'confidentialitate' | 'cookies' | 'date-personale'

const TITLURI: Record<Politica, string> = {
  confidentialitate: 'Confidențialitate',
  cookies: 'Cookies',
  'date-personale': 'Date personale',
}

const LINK = 'text-accent underline decoration-dotted underline-offset-4 hover:text-gold'

function Bloc({ titlu, children }: { titlu: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="hud text-gold">{titlu}</h2>
      <div className="space-y-3 text-sm leading-relaxed text-ink">{children}</div>
    </section>
  )
}

function Lista({ children }: { children: ReactNode }) {
  return <ul className="list-inside list-disc space-y-1.5 marker:text-accent">{children}</ul>
}

function Confidentialitate() {
  return (
    <>
      <p className="text-sm leading-relaxed text-ink">
        „Orarul Sălilor” este un proiect făcut de studenți, pentru studenți, de Asociația Studenților la Matematică și
        Informatică (ASMI). Nu urmărim vizitatorii și nu vindem datele nimănui.
      </p>
      <Bloc titlu="Despre datele din orar">
        <p>
          Orarul este citit <strong>automat</strong> din documentele publicate de facultate pe{' '}
          <a href="https://fmi.unibuc.ro/orar/" target="_blank" rel="noreferrer" className={LINK}>
            fmi.unibuc.ro/orar
          </a>{' '}
          și <strong>poate fi greșit</strong>. Sălile marcate ca libere pot avea, în paralel, evenimente sau activități
          care nu apar în acest orar. Dacă vezi o greșeală, folosește „Raportează o problemă” de sub orar.
        </p>
      </Bloc>
      <Bloc titlu="Rezervarea sălilor">
        <p>
          Persoanele cu cereri de sală aprobate de Decanat au <strong>prioritate absolută și necontestabilă</strong>.
          Folosirea acestui site ca justificare a rezervării sălilor este <strong>total inadmisibilă și nepermisă</strong>.
          Dacă mergi într-o sală nerezervată, ești complet responsabil de toată aparatura și de îngrijirea acelei săli.
        </p>
      </Bloc>
      <Bloc titlu="Responsabilitate">
        <p>
          Decanatul Facultății de Matematică și Informatică din cadrul Universității din București{' '}
          <strong>nu este responsabil</strong> de datele care se află pe acest site; acesta este făcut de studenți,
          pentru studenți.
        </p>
      </Bloc>
      <Bloc titlu="Mai multe">
        <p>
          Ce cookie-uri folosim: <a href={linkRuta('cookies')} className={LINK}>Cookies</a>. Ce date păstrăm despre tine:{' '}
          <a href={linkRuta('date-personale')} className={LINK}>Date personale</a>.
        </p>
      </Bloc>
    </>
  )
}

function Cookies() {
  return (
    <>
      <Bloc titlu="Cookie-uri">
        <p>
          Folosim doar cookie-uri <strong>tehnice</strong>, strict necesare funcționării site-ului, și doar dacă te
          conectezi:
        </p>
        <Lista>
          <li>
            <code className="font-mono text-gold">orar_session</code>: ține minte autentificarea prin contul ASMI; e semnat,
            nu poate fi citit de scripturi și expiră după cel mult 7 zile sau la deconectare;
          </li>
          <li>
            <code className="font-mono text-gold">orar_oauth</code>: există doar cât durează conectarea prin contul ASMI
            (leagă cererea de răspunsul serverului de autentificare).
          </li>
        </Lista>
        <p>Nu folosim cookie-uri de urmărire, de analiză sau de publicitate.</p>
      </Bloc>
      <Bloc titlu="Ce rămâne în browserul tău">
        <p>
          Câteva alegeri de afișare se păstrează doar în browserul tău (localStorage), fără să ajungă la noi: ce
          opționale, facultative sau tutoriate afișezi pe orarul unei grupe, căutările recente și dacă meniul lateral e
          strâns. Le ștergi oricând din setările browserului.
        </p>
      </Bloc>
    </>
  )
}

function DatePersonale() {
  return (
    <>
      <p className="text-sm leading-relaxed text-ink">
        Orarul se poate folosi fără cont. Site-ul procesează doar datele necesare funcționării:
      </p>
      <Bloc titlu="Dacă te conectezi">
        <Lista>
          <li>autentificarea prin SSO-ul ASMI: identificatorul contului, numele, adresa de email și rolurile din cont;</li>
          <li>sesiunea de conectare, ca să rămâi conectat și să te poți deconecta de oriunde; expiră singură;</li>
          <li>
            grupa pe care ți-o alegi și preferințele tale de afișare (semigrupă, opționale), ca „Orarul meu” să ți se
            deschidă la fel de pe orice dispozitiv;
          </li>
          <li>dacă ești profesor și ceri legarea contului de orarul tău, profesorul ales.</li>
        </Lista>
      </Bloc>
      <Bloc titlu="Dacă raportezi o problemă">
        <p>
          Păstrăm mesajul, pagina și activitatea despre care e vorba, adresa de contact, doar dacă o completezi, și
          contul, dacă ești conectat. Le vede doar echipa care tratează sesizările. Adresa IP e folosită doar pe moment,
          ca să limităm trimiterile repetate, și nu se salvează.
        </p>
      </Bloc>
      <Bloc titlu="Unde rămân">
        <p>
          Datele rămân pe serverul acestui site și nu sunt transmise către terți. Profilul tău (nume, email, parolă) îl
          administrezi în{' '}
          <a href="https://asmi.ro" target="_blank" rel="noreferrer" className={LINK}>
            contul ASMI
          </a>
          ; pentru ștergerea datelor de pe acest site, scrie-ne prin asmi.ro.
        </p>
      </Bloc>
    </>
  )
}

export function PoliticiView({ politica }: { politica: Politica }) {
  return (
    <Pagina eticheta={<a href={linkRuta('acasa')} className="hover:text-ink">← Prima pagină</a>} titlu={TITLURI[politica]}>
      <div className="max-w-3xl space-y-8">
        {politica === 'confidentialitate' ? <Confidentialitate /> : politica === 'cookies' ? <Cookies /> : <DatePersonale />}
      </div>
      <nav aria-label="Politici" className="flex flex-wrap gap-4 border-t-[3px] border-dotted border-line pt-5 text-sm">
        {(Object.keys(TITLURI) as Politica[])
          .filter((p) => p !== politica)
          .map((p) => (
            <a key={p} href={linkRuta(p)} className={LINK}>
              {TITLURI[p]}
            </a>
          ))}
      </nav>
    </Pagina>
  )
}
