const API_URL = 'http://127.0.0.1:8000/api'

export interface ApiCategory {
  id: number
  name: string
}

export interface ApiUser {
  id: number
  username: string
  email: string
}

export interface AuthResponse {
  access_token: string
  token_type: string
  user: ApiUser
}

export interface RegisterData {
  username: string
  email: string
  password: string
}

export interface LoginData {
  email: string
  password: string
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

export interface ApiAchievement {
  id: string
  title: string
  description: string
  unlocked: boolean
}

export interface ApiAchievementNotification {
  id: string
  title: string
  description: string
}

export interface ApiImpressionCreatedResponse {
  impression: ApiImpression
  new_achievements: ApiAchievementNotification[]
}

export type ImpressionCreate = Omit<ApiImpression, 'id'>

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = localStorage.getItem('access_token')

  const response = await fetch(`${API_URL}${endpoint}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  })

    if (!response.ok) {
    let message = 'Произошла ошибка. Попробуйте ещё раз.'

    try {
      const data = await response.json()
      message = data.detail || message
    } catch {
      // Если сервер вернул не JSON, оставляем стандартное сообщение.
    }

    throw new Error(message)
  }

  return response.json() as Promise<T>
}

export function registerUser(data: RegisterData): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(data),
  })
}

export function loginUser(data: LoginData): Promise<AuthResponse> {
  return request<AuthResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(data),
  })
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
): Promise<ApiImpressionCreatedResponse> {
  return request<ApiImpressionCreatedResponse>('/impressions', {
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

export function getAchievements(): Promise<ApiAchievement[]> {
  return request<ApiAchievement[]>('/achievements')
}