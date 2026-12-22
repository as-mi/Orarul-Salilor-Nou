import type { ReactNode } from 'react'
import { dataOraRo, useApi, type Overview, type Termen } from '../admin/api'
import { AdminPage, Buton, Mesaj, SeIncarca, Sectiune } from '../admin/ui'
import { ADMIN_NAV, type AdminView } from './AdminPanel'
import { STARI_CAMPANIE } from '../tutoriate/api'

type Ton = 'ok' | 'atentie' | 'urgent' | 'neutru'
const CULOARE: Record<Ton, string> = {
  ok: 'var(--color-grass)',
  atentie: 'var(--color-gold)',
  urgent: 'var(--color-coral)',
  neutru: 'var(--color-line)',
}

/* O stare pe un rând: pătrățel colorat + text. */
function Stare({ ton, children }: { ton: Ton; children: ReactNode }) {
  return (
    <p className="flex items-start gap-2.5 text-sm text-ink">
      <span className="mt-1.5 h-2.5 w-2.5 shrink-0" style={{ background: CULOARE[ton] }} aria-hidden="true" />
      <span className="min-w-0">{children}</span>
    </p>
  )
}

/* Listă scurtă „ce urmează”: data în stânga, textul în dreapta. */
function Lista({ randuri }: { randuri: { cheie: string | number; cand: string; ce: ReactNode }[] }) {
  return (
    <ul className="mt-3 space-y-1.5 text-sm">
      {randuri.map((r) => (
        <li key={r.cheie} className="grid grid-cols-[7.5rem_1fr] gap-3 bg-surface-2 px-3 py-2">
          <span className="text-ink-muted">{r.cand}</span>
          <span className="min-w-0 break-words text-ink">{r.ce}</span>
        </li>
      ))}
    </ul>
  )
}

const zi = (iso: string) =>
  new Date(`${iso.slice(0, 10)}T12:00`).toLocaleDateString('ro-RO', { weekday: 'short', day: 'numeric', month: 'short' })
/* „o sesizare nouă”, „3 sesizări noi”, „20 de sesizări noi” (unu vine cu articolul lui) */
const plural = (n: number, unu: string, multe: string) =>
  n === 1 ? unu : n % 100 === 0 || n % 100 >= 20 ? `${n} de ${multe}` : `${n} ${multe}`
const ROLURI: Record<string, [string, string]> = {
  admin: ['admin', 'admini'],
  voluntar: ['voluntar', 'voluntari'],
  profesor: ['profesor', 'profesori'],
  student: ['student', 'studenți'],
}

function textTermen(t: Termen): [Ton, string] {
  if (t.stare === 'ok') return ['ok', `${t.an}: completă`]
  if (t.stare === 'intarziat') return ['urgent', `${t.an}: termen depășit de ${-t.zile_ramase} zile`]
  return ['atentie', `${t.an}: de completat, mai sunt ${t.zile_ramase} zile`]
}

/* Pentru fiecare secțiune din meniu, în aceeași ordine, doar ce cere atenție sau ce urmează. */
export function AdminOverview({ onNavigate, vizibile }: { onNavigate: (v: AdminView) => void; vizibile: AdminView[] }) {
  const { data, eroare } = useApi<Overview>('/api/admin/overview')

  const carduri: Partial<Record<AdminView, ReactNode>> = data
    ? {
        citire: data.citire && (
          <>
            {!data.citire.ultima ? (
              <Stare ton="neutru">Nicio citire de pe site încă.</Stare>
            ) : (
              <Stare
                ton={{ asteapta: 'atentie', ruleaza: 'atentie', gata: 'ok', esuat: 'urgent' }[data.citire.ultima.stare] as Ton}
              >
                Ultima citire, {data.citire.ultima.an} · sem. {data.citire.ultima.semestru}:{' '}
                {{ asteapta: 'așteaptă să pornească', ruleaza: 'rulează acum', gata: 'terminată', esuat: 'a eșuat' }[data.citire.ultima.stare]}
                <span className="text-ink-muted">
                  {' '}
                  · {dataOraRo(data.citire.ultima.terminat_la ?? data.citire.ultima.creat_la)}
                </span>
              </Stare>
            )}
            {data.citire.in_lucru > 1 && <Stare ton="atentie">{data.citire.in_lucru} citiri în lucru</Stare>}
          </>
        ),
        sesizari: data.sesizari &&
          (data.sesizari.noi > 0 ? (
            <Stare ton="atentie">
              <strong>{plural(data.sesizari.noi, 'o sesizare nouă', 'sesizări noi')}</strong> de la vizitatori, netratate încă
            </Stare>
          ) : (
            <Stare ton="ok">Nicio sesizare nouă</Stare>
          )),
        sali: data.sali && (
          <>
            <Stare ton={data.sali.azi ? 'atentie' : 'neutru'}>
              Azi: {data.sali.azi ? plural(data.sali.azi, 'o rezervare', 'rezervări') : 'nicio rezervare'}
            </Stare>
            {data.sali.blocate > 0 && (
              <Stare ton="urgent">{plural(data.sali.blocate, 'o sală blocată', 'săli blocate')} (nu apar ca libere)</Stare>
            )}
            {data.sali.urmatoare.length > 0 && (
              <Lista
                randuri={data.sali.urmatoare.map((r, i) => ({
                  cheie: i,
                  cand: `${zi(r.data)}, ${r.de}`,
                  ce: (
                    <>
                      {r.sala}
                      {r.motiv && <span className="text-ink-muted"> · {r.motiv}</span>}
                    </>
                  ),
                }))}
              />
            )}
          </>
        ),
        structura: data.structura && (
          <div className="space-y-2">
            {data.structura.termene.map((t) => {
              const [ton, text] = textTermen(t)
              return (
                <Stare key={t.an} ton={ton}>
                  {text}
                </Stare>
              )
            })}
          </div>
        ),
        calendar: data.calendar && (
          <>
            <Stare ton="neutru">Luna aceasta: {data.calendar.luna ? plural(data.calendar.luna, 'un eveniment', 'evenimente') : 'niciun eveniment'}</Stare>
            {data.calendar.urmatoare.length > 0 ? (
              <Lista
                randuri={data.calendar.urmatoare.map((e) => ({
                  cheie: e.id,
                  cand: e.toata_ziua ? zi(e.inceput) : `${zi(e.inceput)}, ${e.inceput.slice(11, 16)}`,
                  ce: (
                    <>
                      {e.titlu}
                      {!e.public && <span className="text-ink-muted"> · privat</span>}
                    </>
                  ),
                }))}
              />
            ) : (
              <Stare ton="atentie">Niciun eveniment planificat de acum încolo</Stare>
            )}
          </>
        ),
        tutoriate: data.tutoriate && (
          <>
            {data.tutoriate.campanie ? (
              <Stare ton={data.tutoriate.campanie.stare === 'draft' ? 'atentie' : 'neutru'}>
                Campania {data.tutoriate.campanie.an} · sem. {data.tutoriate.campanie.semestru}:{' '}
                <strong>{STARI_CAMPANIE[data.tutoriate.campanie.stare]}</strong>
                <span className="text-ink-muted">
                  {' '}
                  · {plural(data.tutoriate.campanie.pozitii, 'o poziție', 'poziții')} · {plural(data.tutoriate.campanie.aplicatii, 'o aplicație', 'aplicații')}
                </span>
              </Stare>
            ) : (
              <Stare ton="neutru">Nicio campanie de tutoriate încă.</Stare>
            )}
            {data.tutoriate.aplicatii_noi > 0 && (
              <Stare ton="atentie">
                <strong>{plural(data.tutoriate.aplicatii_noi, 'o aplicație nouă', 'aplicații noi')}</strong> de evaluat
              </Stare>
            )}
            {data.tutoriate.de_gestionat !== null &&
              (data.tutoriate.de_gestionat > 0 ? (
                <Stare ton="urgent">{plural(data.tutoriate.de_gestionat, 'o materie', 'materii')} de gestionat manual</Stare>
              ) : (
                <Stare ton="ok">Toți studenții pot ajunge la un tutoriat</Stare>
              ))}
          </>
        ),
        users: data.utilizatori && (
          <Stare ton="neutru">
            {plural(data.utilizatori.total, 'un cont', 'conturi')}
            {Object.keys(ROLURI)
              .filter((r) => data.utilizatori!.pe_rol[r as keyof typeof data.utilizatori.pe_rol])
              .map((r) => {
                const n = data.utilizatori!.pe_rol[r as keyof typeof data.utilizatori.pe_rol]!
                return (
                  <span key={r} className="text-ink-muted">
                    {' '}
                    · {plural(n, `1 ${ROLURI[r][0]}`, ROLURI[r][1])}
                  </span>
                )
              })}
          </Stare>
        ),
        interfata: data.interfata && (
          <>
            <Stare ton="neutru">
              Acum: fundal <strong>{data.interfata.fundal ?? 'cerul cu stele'}</strong>, footer{' '}
              <strong>{data.interfata.footer ?? 'valurile'}</strong>
            </Stare>
            {data.interfata.urmatoarea && (
              <Stare ton="neutru">
                Din {zi(data.interfata.urmatoarea.data)}: fundal {data.interfata.urmatoarea.fundal ?? 'cerul cu stele'}, footer{' '}
                {data.interfata.urmatoarea.footer ?? 'valurile'}
              </Stare>
            )}
          </>
        ),
        incarcare: data.incarcare && (
          <>
            {data.incarcare.perioada ? (
              <Stare ton={data.incarcare.perioada.implicita ? 'ok' : 'atentie'}>
                Pe site: <strong>{data.incarcare.perioada.an} · sem. {data.incarcare.perioada.semestru}</strong>
                <span className="text-ink-muted">
                  {' '}
                  · {data.incarcare.perioada.implicita ? 'aleasă ca implicită' : 'cea mai recentă cu ore (nicio perioadă implicită)'}
                </span>
              </Stare>
            ) : (
              <Stare ton="urgent">Niciun orar încărcat încă</Stare>
            )}
            {data.incarcare.ultimul_import && (
              <Stare ton="neutru">
                Ultimul import: {data.incarcare.ultimul_import.an} · sem. {data.incarcare.ultimul_import.semestru}
                {data.incarcare.ultimul_import.ingestat_la && `, ${dataOraRo(data.incarcare.ultimul_import.ingestat_la)}`}
              </Stare>
            )}
            <p className="mt-3 text-xs text-ink-muted">
              {data.incarcare.numere.ore} ore · {data.incarcare.numere.grupe} formațiuni · {data.incarcare.numere.sali} săli ·{' '}
              {data.incarcare.numere.profesori} profesori · {data.incarcare.numere.materii} materii
            </p>
          </>
        ),
      }
    : {}

  const sectiuni = ADMIN_NAV.filter((n) => n.id !== 'overview' && vizibile.includes(n.id) && carduri[n.id])

  return (
    <AdminPage titlu="Overview" descriere="Pentru fiecare secțiune, ce cere atenție sau ce urmează.">
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data ? (
        <SeIncarca />
      ) : (
        <div className="@container">
          <div className="grid gap-6 @3xl:grid-cols-2">
            {sectiuni.map((n) => (
              <Sectiune key={n.id} titlu={n.label} actiuni={<Buton onClick={() => onNavigate(n.id)}>Deschide</Buton>}>
                <div className="space-y-2">{carduri[n.id]}</div>
              </Sectiune>
            ))}
          </div>
        </div>
      )}
    </AdminPage>
  )
}
