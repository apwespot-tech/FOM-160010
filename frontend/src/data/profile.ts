
import { ref } from 'vue'

interface StoredUser {
  id: number
  username?: string
}

function getProfileKey(): string | null {
  const userData = localStorage.getItem('user')

  if (!userData) return null

  try {
    const user = JSON.parse(userData) as StoredUser
    return `profile-name-${user.id}`
  } catch {
    return null
  }
}

function getInitialProfileName(): string {
  const key = getProfileKey()

  if (key) {
    const savedName = localStorage.getItem(key)
    if (savedName) return savedName
  }

  const userData = localStorage.getItem('user')

  if (userData) {
    try {
      const user = JSON.parse(userData) as StoredUser
      return user.username || 'Мой профиль'
    } catch {
      // Используем имя по умолчанию
    }
  }

  return 'Мой профиль'
}

export const profileName = ref(getInitialProfileName())

export function loadProfileName(): void {
  profileName.value = getInitialProfileName()
}

export function saveProfileName(name: string): void {
  const key = getProfileKey()

  if (key) {
    localStorage.setItem(key, name)
  }
}
