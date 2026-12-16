import { useCallback, useEffect, useState } from 'react'

/* Apelurile către backend. Erorile FastAPI ({detail}) devin mesaje lizibile. */

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message)
  }
}

async function trimite(url: string, init?: RequestInit): Promise<Response> {
  let res: Response
  try {
    res = await fetch(url, { credentials: 'same-origin', ...init })
  } catch {
    throw new ApiError('serverul nu răspunde', 0)
  }
  if (!res.ok) {
    let mesaj = `eroare ${res.status}`
    try {
      const j = await res.json()
      if (typeof j.detail === 'string') mesaj = j.detail
      else if (Array.isArray(j.detail))
        mesaj = j.detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(-1)[0] ?? ''}: ${d.msg}`).join('; ')
    } catch {
      /* răspuns fără JSON */
    }
    throw new ApiError(mesaj, res.status)
  }
  return res
}

async function cerere<T>(url: string, init?: RequestInit): Promise<T> {
  return (await (await trimite(url, init)).json()) as T
}

/* Numele fișierului din `Content-Disposition` (întâi `filename*`, cu diacritice). */
function numeFisier(antet: string | null, implicit: string): string {
  const utf8 = antet?.match(/filename\*=UTF-8''([^;]+)/i)
  if (utf8) return decodeURIComponent(utf8[1])
  return antet?.match(/filename="([^"]+)"/i)?.[1] ?? implicit
}

/* Un fișier cerut prin POST (ex. calendarul .ics), descărcat în browser. */
async function descarca(url: string, body: unknown, implicit: string): Promise<string> {
  const res = await trimite(url, json('POST', body))
  const nume = numeFisier(res.headers.get('Content-Disposition'), implicit)
  const legatura = URL.createObjectURL(await res.blob())
  const a = document.createElement('a')
  a.href = legatura
  a.download = nume
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(legatura), 1000)
  return nume
}

const json = (method: string, body?: unknown): RequestInit => ({
  method,
  headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
  body: body === undefined ? undefined : JSON.stringify(body),
})

export const api = {
  get: <T>(url: string) => cerere<T>(url),
  post: <T>(url: string, body?: unknown) => cerere<T>(url, json('POST', body)),
  put: <T>(url: string, body: unknown) => cerere<T>(url, json('PUT', body)),
  del: <T>(url: string) => cerere<T>(url, json('DELETE')),
  form: <T>(url: string, data: FormData) => cerere<T>(url, { method: 'POST', body: data }),
  descarca,
}

/* Citește un URL la montare și la `reincarca()`. */
export function useApi<T>(url: string | null) {
  const [data, setData] = useState<T | null>(null)
  const [eroare, setEroare] = useState<string | null>(null)
  const [seIncarca, setSeIncarca] = useState(url !== null)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    if (url === null) return
    let anulat = false
    setSeIncarca(true)
    api
      .get<T>(url)
      .then((d) => {
        if (!anulat) {
          setData(d)
          setEroare(null)
        }
      })
      .catch((e: Error) => !anulat && setEroare(e.message))
      .finally(() => !anulat && setSeIncarca(false))
    return () => {
      anulat = true
    }
  }, [url, tick])

  const reincarca = useCallback(() => setTick((t) => t + 1), [])
  return { data, setData, eroare, seIncarca, reincarca }
}

