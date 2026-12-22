import { linkRuta } from '../lib/ruta'
import { Insigna } from '../components/ui'
import { ZILE_AFISARE } from '../orar/api'
import type { Exceptie, TutoriatPublic } from './api'

/* Un tutoriat pe pagina publică: când, unde, cine îl ține, linkurile grupului, ultimul anunț
   și excepțiile din săptămâna curentă. */

const ZI_ANUNT_NOU = 7 * 24 * 3600 * 1000
const link = 'text-accent underline decoration-dotted underline-offset-4 hover:text-gold'

const zi = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('ro-RO', { weekday: 'long', day: 'numeric', month: 'long' })

function textExceptie(e: Exceptie): string {
  if (e.fel === 'anulat') return `Anulat ${zi(e.data)}`
  const unde = e.sala_noua ? `, sala ${e.sala_noua}` : ''
  return `Mutat de ${zi(e.data)} pe ${e.data_noua ? zi(e.data_noua) : '?'}, ${e.inceput_nou ?? ''}–${e.sfarsit_nou ?? ''}${unde}`
}

export function CardTutoriat({ t, alAmeu, ales, onAlege }: { t: TutoriatPublic; alAmeu: boolean; ales?: boolean; onAlege?: (ales: boolean) => void }) {
  const anuntNou = t.ultimul_anunt && Date.now() - new Date(t.ultimul_anunt.creat_la).getTime() < ZI_ANUNT_NOU
  return (
    <li className="space-y-1.5 bg-canvas p-3 text-sm">
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
        <span className="w-32 shrink-0 font-mono text-base text-ink-muted">
          {ZILE_AFISARE[t.zi] ?? t.zi} {t.inceput}–{t.sfarsit}
        </span>
        <span className="min-w-0 flex-1 font-semibold text-ink">{t.materie}</span>
        {alAmeu && <Insigna ton="ok">seria ta</Insigna>}
        {t.sala &&
          (t.sala_slug ? (
            <a href={linkRuta('sala', t.sala_slug)} className={link}>
              {t.sala}
            </a>
          ) : (
            <span className="text-ink-muted">{t.sala}</span>
          ))}
      </div>
      {t.tutori.length > 0 && <p className="text-ink-muted">Ținut de {t.tutori.join(', ')}</p>}
      {t.descriere && <p className="text-ink">{t.descriere}</p>}
      {t.exceptii.map((e) => (
        <p key={e.id} className={e.fel === 'anulat' ? 'text-coral' : 'text-gold'}>
          {textExceptie(e)}
          {e.motiv && <span className="text-ink-muted"> · {e.motiv}</span>}
        </p>
      ))}
      {t.ultimul_anunt && (
        <p className="whitespace-pre-line break-words text-ink">
          {anuntNou && (
            <span className="mr-2">
              <Insigna ton="avertisment">anunț nou</Insigna>
            </span>
          )}
          {t.ultimul_anunt.text}
        </p>
      )}
      {onAlege && (
        <label className="flex min-h-11 items-center gap-2 text-ink">
          <input type="checkbox" className="h-4 w-4 accent-[var(--color-accent)]" checked={!!ales} onChange={(e) => onAlege(e.target.checked)} />
          În „Orarul meu” (și în calendarul exportat)
        </label>
      )}
      {(t.link_whatsapp || t.link_github) && (
        <p className="flex flex-wrap gap-x-4">
          {t.link_whatsapp && (
            <a href={t.link_whatsapp} target="_blank" rel="noopener noreferrer" className={link}>
              Grupul de WhatsApp<span className="sr-only"> (se deschide într-o filă nouă)</span>
            </a>
          )}
          {t.link_github && (
            <a href={t.link_github} target="_blank" rel="noopener noreferrer" className={link}>
              Materialele pe GitHub<span className="sr-only"> (se deschide într-o filă nouă)</span>
            </a>
          )}
        </p>
      )}
    </li>
  )
}
