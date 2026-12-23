
const API_URL = 'http://127.0.0.1:8000/api'

export interface ApiCategory {
  id: number
  name: string
}

export interface ApiImpression {
  id: number
  title: string
  description: string
  date: string
  image: string | null
  size: 'large' | 'medium' | 'small'
  is_favorite: boolean
  category_id: number
}

export type ImpressionCreate = Omit<ApiImpression, 'id'>

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    const message = await response.text()
    throw new Error(`Ошибка API (${response.status}): ${message}`)
  }

  return response.json() as Promise<T>
}

export function getCategories(): Promise<ApiCategory[]> {
  return request<ApiCategory[]>('/categories')
}

export function getImpressions(): Promise<ApiImpression[]> {
  return request<ApiImpression[]>('/impressions')
}

export function getImpression(id: number): Promise<ApiImpression> {
  return request<ApiImpression>(`/impressions/${id}`)
}

export function createImpression(
  data: ImpressionCreate
): Promise<ApiImpression> {
  return request<ApiImpression>('/impressions', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function updateImpression(
  id: number,
  data: ImpressionCreate
): Promise<ApiImpression> {
  return request<ApiImpression>(`/impressions/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  })
}

export function deleteImpression(id: number): Promise<{ message: string }> {
  return request<{ message: string }>(`/impressions/${id}`, {
    method: 'DELETE',
  })
}
