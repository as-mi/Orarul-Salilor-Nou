import { useMemo, useState, type CSSProperties } from "react";
import { api, useApi } from "../../lib/http";
import type { CorecturaInvatata, MemorieCorecturi as Memorie } from "../api";
import { Buton, INPUT, Mesaj, SeIncarca, Sectiune } from "../ui";

/* Memoria corecturilor (backend: app/citire_web/memorie.py): ce a corectat adminul înainte de
   import, ținut minte pentru citirile următoare. Aici se vede și se poate „uita” o corectură
   învățată greșit. */

const CAMPURI: Record<string, string> = {
  formatiune: "formațiune",
  materie: "materie",
  profesor: "profesor",
  sala: "sală",
  tip: "tip",
  frecventa: "frecvență",
  saptamani: "săptămâni",
  semigrupa: "semigrupă",
  sectiune: "secțiune",
};

/* Fontul pixelat al aplicației nu deosebește `O` de `0` și `l` de `1` — exact greșelile OCR-ului.
   Valorile se arată cu un font monospațiat obișnuit, cu zero tăiat. */
const TEXT_EXACT: CSSProperties = {
  fontFamily:
    'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace',
  fontVariantNumeric: "slashed-zero",
};

/* Partea care diferă între ce s-a citit și corectură (după prefixul și sufixul comune),
   evidențiată: la `Amf.5O1 → Amf.501` se vede că greșeala e `O` în loc de `0`. */
function Diferenta({
  text,
  fata,
  ton,
}: {
  text: string;
  fata: string;
  ton: "citit" | "corect";
}) {
  let i = 0;
  while (i < text.length && i < fata.length && text[i] === fata[i]) i++;
  let j = 0;
  while (
    j < text.length - i &&
    j < fata.length - i &&
    text[text.length - 1 - j] === fata[fata.length - 1 - j]
  )
    j++;
  const mijloc = text.slice(i, text.length - j);
  return (
    <span
      style={TEXT_EXACT}
      className={`min-w-0 break-words ${ton === "citit" ? "text-coral" : "text-grass"}`}
    >
      {text.slice(0, i)}
      {mijloc && (
        <mark
          className={`px-0.5 text-void ${ton === "citit" ? "bg-coral" : "bg-grass"}`}
        >
          {mijloc}
        </mark>
      )}
      {text.slice(text.length - j)}
    </span>
  );
}

/* Pragurile din backend (memorie.py): GREUTATE_SIGURA și GREUTATE_MINIMA. Orientative aici —
   „sigur” mai cere și ca varianta să nu fie contrazisă. */
const GREUTATE_SIGURA = 2.5;
const GREUTATE_MINIMA = 0.1;
const stare = (g: number) =>
  g >= GREUTATE_SIGURA ? "sigura" : g >= GREUTATE_MINIMA ? "propusa" : "uitata";
const STARE = {
  sigura: {
    clasa: "text-grass",
    titlu: "Destul de susținută ca să treacă direct (dacă nu e contrazisă)",
  },
  propusa: { clasa: "text-ink", titlu: "Se propune, dar rămâne de verificat" },
  uitata: {
    clasa: "text-ink-muted line-through",
    titlu: "Prea veche sau din altă perioadă: nu se mai propune",
  },
} as const;

export function MemorieCorecturi() {
  const { data, eroare, reincarca } = useApi<Memorie>(
    "/api/admin/citire-web-memorie",
  );
  const [deschis, setDeschis] = useState(false);
  const [q, setQ] = useState("");
  const [eroareUita, setEroareUita] = useState<string | null>(null);

  const lista = useMemo(() => {
    const cauta = q.trim().toLowerCase();
    return (data?.corecturi ?? []).filter(
      (c) =>
        !cauta ||
        [c.citit, c.corect, CAMPURI[c.camp] ?? c.camp].some((x) =>
          x.toLowerCase().includes(cauta),
        ),
    );
  }, [data, q]);

  const uita = async (c: CorecturaInvatata) => {
    setEroareUita(null);
    try {
      await api.post("/api/admin/citire-web-memorie/uita", {
        camp: c.camp,
        citit: c.citit,
        corect: c.corect,
      });
      reincarca();
    } catch (e) {
      setEroareUita((e as Error).message);
    }
  };

  const n = data?.corecturi.length ?? 0;
  return (
    <Sectiune
      titlu="Memoria corecturilor"
      actiuni={
        n > 0 && (
          <Buton onClick={() => setDeschis((d) => !d)} aria-expanded={deschis}>
            {deschis ? "Ascunde" : `Vezi cele ${n}`}
          </Buton>
        )
      }
    >
      <div className="space-y-2 text-sm text-ink-muted">
        <p>
          La fiecare import, aplicația reține ce ai corectat față de ce a citit
          OCR-ul. La citirile următoare, aceeași greșeală se corectează singură.
          Câmpurile completate așa sunt marcate cu ◆ în coadă.
        </p>
        <p>
          Fiecare corectură are o <span className="text-ink">greutate</span>, ca
          într-o serie de timp: scade la jumătate în fiecare an și contează mai
          mult dacă e din aceeași perioadă cu citirea nouă — același an
          universitar ×2, același an și semestru ×4 față de alt an. Cu greutate
          mică (de exemplu, o singură dată), corectura apare precompletată, dar
          tot de verificat; cu greutate mare (≈ 3 apariții recente sau 2 citiri)
          și fără contraziceri, trece direct.
        </p>
      </div>
      {eroare && <Mesaj ton="eroare">{eroare}</Mesaj>}
      {!data && !eroare && <SeIncarca />}
      {data && (
        <p className="mt-3 text-sm text-ink">
          {n === 0
            ? "Nimic învățat încă: memoria se umple la primul import al unei citiri."
            : n === 1
              ? "1 corectură învățată"
              : `${n} corecturi învățate`}
          {data.tinta && n > 0 && (
            <span className="text-ink-muted">
              {" · "}greutăți pentru o citire nouă din {data.tinta.an}, sem.{" "}
              {data.tinta.semestru}
            </span>
          )}
          {data.confirmari > 0 && (
            <span className="text-ink-muted">
              {" · "}
              {data.confirmari === 1
                ? "1 valoare nesigură confirmată"
                : `${data.confirmari} valori nesigure confirmate`}
            </span>
          )}
        </p>
      )}
      {eroareUita && <Mesaj ton="eroare">{eroareUita}</Mesaj>}
      {deschis && n > 0 && (
        <div className="mt-4 space-y-3">
          <label className="block max-w-sm">
            <span className="sr-only">Caută o corectură</span>
            <input
              className={INPUT}
              placeholder="caută…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </label>
          <ul className="space-y-1">
            {lista.map((c) => (
              <li
                key={`${c.camp}|${c.citit}|${c.corect}`}
                className="flex flex-wrap items-center gap-x-3 gap-y-1 bg-canvas px-3 py-2 text-sm"
              >
                <span className="w-24 shrink-0 text-xs text-ink-muted">
                  {CAMPURI[c.camp] ?? c.camp}
                </span>
                <span className="sr-only">citit </span>
                <Diferenta text={c.citit} fata={c.corect} ton="citit" />
                <span aria-hidden="true" className="text-ink-muted">
                  →
                </span>
                <span className="sr-only">corectat în </span>
                {c.corect ? (
                  <Diferenta text={c.corect} fata={c.citit} ton="corect" />
                ) : (
                  <span className="text-ink-muted">(gol)</span>
                )}
                <span className="ml-auto flex flex-wrap items-center justify-end gap-x-3 gap-y-1 text-xs text-ink-muted">
                  <span title={c.perioade.join(", ")}>
                    {c.perioade[0]}
                    {c.perioade.length > 1 && ` +${c.perioade.length - 1}`}
                  </span>
                  <span>
                    ×{c.aparitii}
                    {c.citiri > 1 && ` · ${c.citiri} citiri`}
                  </span>
                  <span
                    className={`font-mono ${STARE[stare(c.greutate)].clasa}`}
                    title={STARE[stare(c.greutate)].titlu}
                  >
                    greutate {c.greutate.toFixed(2)}
                  </span>
                  <button
                    type="button"
                    onClick={() => void uita(c)}
                    className="min-h-9 px-2 text-xs text-coral underline decoration-dotted underline-offset-4 hover:text-gold"
                    aria-label={`Uită corectura ${c.citit} → ${c.corect}`}
                  >
                    uită
                  </button>
                </span>
              </li>
            ))}
          </ul>
          {lista.length === 0 && (
            <p className="text-sm text-ink-muted">
              Nicio corectură nu se potrivește.
            </p>
          )}
        </div>
      )}
    </Sectiune>
  );
}
