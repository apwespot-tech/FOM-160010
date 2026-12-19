import type { ApiErrorEnvelope, ApiWarning, AuthResponse } from '@/types'

const API_PREFIX = '/api/v1'

let accessToken: string | null = null
let authFailureHandler: (() => void) | null = null
let refreshPromise: Promise<AuthResponse | null> | null = null

export function setAccessToken(token: string | null): void {
  accessToken = token
}

export function getAccessToken(): string | null {
  return accessToken
}

export function setAuthFailureHandler(handler: (() => void) | null): void {
  authFailureHandler = handler
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details: unknown = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }

  get warnings(): ApiWarning[] {
    if (this.code !== 'odometer_confirmation_required') return []
    const details = this.details as { warnings?: ApiWarning[] } | null
    return details?.warnings ?? []
  }

  get fieldErrors(): Record<string, string> {
    const result: Record<string, string> = {}
    if (Array.isArray(this.details)) {
      for (const item of this.details as Array<{ field?: string; message?: string }>) {
        if (item.field && item.message && !result[item.field]) {
          result[item.field] = translateFieldMessage(item.message)
        }
      }
    }
    return result
  }
}

function translateFieldMessage(message: string): string {
  const map: Record<string, string> = {
    'Field required': 'Поле обязательно для заполнения',
    'Input should be a valid number': 'Введите число',
    'Input should be a valid integer': 'Введите целое число',
    'Input should be a valid date': 'Укажите корректную дату',
    'Input should be a valid email address': 'Укажите корректный email',
  }
  return map[message] ?? message
}

interface RequestOptions {
  method?: string
  body?: unknown
  query?: Record<string, string | number | boolean | null | undefined>
  skipAuthRefresh?: boolean
}

function buildUrl(path: string, query?: RequestOptions['query']): string {
  const url = `${API_PREFIX}${path}`
  if (!query) return url
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const qs = params.toString()
  return qs ? `${url}?${qs}` : url
}

async function parseError(response: Response): Promise<ApiError> {
  let code = 'request_failed'
  let message = 'Не удалось выполнить запрос. Попробуйте ещё раз.'
  let details: unknown = null
  try {
    const data = (await response.json()) as Partial<ApiErrorEnvelope> & { detail?: string }
    if (data.error) {
      code = data.error.code
      message = data.error.message
      details = data.error.details ?? null
    } else if (typeof data.detail === 'string') {
      message = data.detail
    }
  } catch {
    // non-JSON error response
  }
  return new ApiError(response.status, code, message, details)
}

export async function refreshSession(): Promise<AuthResponse | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const response = await fetch(buildUrl('/auth/refresh'), {
          method: 'POST',
          credentials: 'include',
          headers: { Accept: 'application/json' },
        })
        if (!response.ok) return null
        const data = (await response.json()) as AuthResponse
        setAccessToken(data.access_token)
        return data
      } catch {
        return null
      }
    })().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

async function performRequest<T>(url: string, options: RequestOptions): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const hasBody = options.body !== undefined
  if (hasBody) headers['Content-Type'] = 'application/json'
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`

  const response = await fetch(url, {
    method: options.method ?? 'GET',
    headers,
    credentials: 'include',
    body: hasBody ? JSON.stringify(options.body) : undefined,
  })

  if (options.skipAuthRefresh && response.status === 401) {
    throw await parseError(response)
  }
  if (response.status === 401) {
    const refreshed = await refreshSession()
    if (refreshed) {
      headers.Authorization = `Bearer ${refreshed.access_token}`
      const retried = await fetch(url, {
        method: options.method ?? 'GET',
        headers,
        credentials: 'include',
        body: hasBody ? JSON.stringify(options.body) : undefined,
      })
      if (retried.ok) return parseBody<T>(retried)
      const error = await parseError(retried)
      if (retried.status === 401) authFailureHandler?.()
      throw error
    }
    authFailureHandler?.()
    throw await parseError(response)
  }
  if (!response.ok) throw await parseError(response)
  return parseBody<T>(response)
}

async function parseBody<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  return performRequest<T>(buildUrl(path, options.query), options)
}

export const api = {
  get<T>(path: string, query?: RequestOptions['query']): Promise<T> {
    return request<T>(path, { method: 'GET', query })
  },
  post<T>(path: string, body?: unknown, options: Partial<RequestOptions> = {}): Promise<T> {
    return request<T>(path, { method: 'POST', body, ...options })
  },
  patch<T>(path: string, body?: unknown, options: Partial<RequestOptions> = {}): Promise<T> {
    return request<T>(path, { method: 'PATCH', body, ...options })
  },
  delete<T = void>(path: string): Promise<T> {
    return request<T>(path, { method: 'DELETE' })
  },
}

export function getErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'Что-то пошло не так. Попробуйте ещё раз.'
}
