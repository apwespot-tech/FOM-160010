import { defineStore } from 'pinia'
import { ref } from 'vue'

import { api, refreshSession, setAccessToken } from '@/api/client'
import type { AuthResponse, User } from '@/types'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const initialized = ref(false)
  const busy = ref(false)

  async function bootstrap(): Promise<void> {
    if (initialized.value) return
    try {
      const data = await refreshSession()
      if (data) user.value = data.user
    } finally {
      initialized.value = true
    }
  }

  async function login(email: string, password: string): Promise<void> {
    busy.value = true
    try {
      const data = await api.post<AuthResponse>(
        '/auth/login',
        { email, password },
        { skipAuthRefresh: true },
      )
      setAccessToken(data.access_token)
      user.value = data.user
    } finally {
      busy.value = false
    }
  }

  async function register(email: string, password: string, displayName: string): Promise<void> {
    busy.value = true
    try {
      const data = await api.post<AuthResponse>(
        '/auth/register',
        { email, password, display_name: displayName },
        { skipAuthRefresh: true },
      )
      setAccessToken(data.access_token)
      user.value = data.user
    } finally {
      busy.value = false
    }
  }

  async function logout(): Promise<void> {
    try {
      await api.post('/auth/logout')
    } catch {
      // The local session is cleared even if the server is unreachable.
    } finally {
      setAccessToken(null)
      user.value = null
    }
  }

  function handleSessionExpired(): void {
    setAccessToken(null)
    user.value = null
  }

  return {
    user,
    initialized,
    busy,
    bootstrap,
    login,
    register,
    logout,
    handleSessionExpired,
  }
})
