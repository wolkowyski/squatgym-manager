/** Minimal API client: JSON requests with the session token and readable errors. */
const TOKEN_KEY = 'squatgym.token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

export class ApiError extends Error {
  status: number
  /** Field errors, when the API returns them ({ message, fields }). */
  fields: Record<string, string>
  constructor(status: number, message: string, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

type Params = Record<string, string | number | boolean | null | undefined>

function url(path: string, params?: Params) {
  const query = new URLSearchParams()
  Object.entries(params ?? {}).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') query.set(k, String(v))
  })
  const qs = query.toString()
  return `/api${path}${qs ? `?${qs}` : ''}`
}

function detailOf(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown })?.detail
  if (typeof detail === 'string') return detail
  if (detail && typeof detail === 'object' && 'message' in detail) return String((detail as { message: unknown }).message)
  if (Array.isArray(detail) && detail.length) {
    // FastAPI validation errors: show the first one in plain words.
    const first = detail[0] as { loc?: string[]; msg?: string }
    const field = first.loc?.slice(-1)[0]
    return `Revisá el campo ${field ?? ''}: ${first.msg ?? 'valor no válido'}`
  }
  return fallback
}

const send = (address: string, options: RequestInit) => fetch(address, options)
  .catch(() => { throw new ApiError(0, 'No hay conexión con el servidor') })

async function request<T>(method: string, path: string, options: { params?: Params; body?: unknown; form?: FormData } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const token = tokenStore.get()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (options.form) body = options.form
  else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }
  const response = await send(url(path, options.params), { method, headers, body })
  if (response.status === 401 && path !== '/auth/token') {
    tokenStore.clear()
    window.dispatchEvent(new Event('squatgym:logout'))
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null)
    const fields = (data as { detail?: { fields?: Record<string, string> } })?.detail?.fields ?? {}
    throw new ApiError(response.status, detailOf(data, `Error ${response.status}`), fields)
  }
  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export const api = {
  get: <T>(path: string, params?: Params) => request<T>('GET', path, { params }),
  post: <T>(path: string, body?: unknown, params?: Params) => request<T>('POST', path, { body, params }),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, { body }),
  patch: <T>(path: string, body?: unknown) => request<T>('PATCH', path, { body }),
  delete: <T>(path: string) => request<T>('DELETE', path),
  upload: <T>(path: string, form: FormData, method: 'POST' | 'PUT' = 'POST') => request<T>(method, path, { form }),

  async login(username: string, password: string) {
    const form = new URLSearchParams({ username, password })
    const response = await send('/api/auth/token', { method: 'POST', body: form })
    const data = await response.json().catch(() => null)
    if (!response.ok) throw new ApiError(response.status, detailOf(data, 'No se pudo iniciar sesión'))
    tokenStore.set(data.access_token)
  },

  /** Opens a PDF or downloads a CSV that needs the session token. */
  async download(path: string, params?: Params, open = false) {
    const response = await send(url(path, params), { headers: { Authorization: `Bearer ${tokenStore.get()}` } })
    if (!response.ok) throw new ApiError(response.status, 'No se pudo generar el archivo')
    const blob = await response.blob()
    const href = URL.createObjectURL(blob)
    if (open) {
      window.open(href, '_blank')
    } else {
      const name = /filename="([^"]+)"/.exec(response.headers.get('Content-Disposition') ?? '')?.[1] ?? 'archivo'
      const a = document.createElement('a')
      a.href = href
      a.download = name
      a.click()
    }
    setTimeout(() => URL.revokeObjectURL(href), 60_000)
  },
}
