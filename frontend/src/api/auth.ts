import apiClient from './client'

export interface LoginPayload {
  email: string
  password: string
}

export interface RegisterPayload {
  username: string
  email: string
  password: string
}

export interface TokenResponse {
  access_token: string
  token_type: string
}

export interface User {
  id: number
  username: string
  email: string
  created_at: string
}

export const authApi = {
  login: (data: LoginPayload) =>
    apiClient.post<TokenResponse>('/login', data),

  register: (data: RegisterPayload) =>
    apiClient.post<User>('/users/', data),

  getMe: () =>
    apiClient.get<User>('/users/me')
}