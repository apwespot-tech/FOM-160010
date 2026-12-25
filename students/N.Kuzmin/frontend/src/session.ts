import { readonly, shallowRef } from 'vue'
import type { Session } from './types'

const storageKey = 'kladovaya.session'

function readSession(): Session | null {
  try {
    const saved = sessionStorage.getItem(storageKey)
    const value = saved ? JSON.parse(saved) : null
    return typeof value?.token === 'string' && typeof value.user?.email === 'string' ? value : null
  } catch {
    return null
  }
}

const activeSession = shallowRef<Session | null>(readSession())
export const session = readonly(activeSession)

export function setSession(value: Session | null) {
  activeSession.value = value
  try {
    if (value) sessionStorage.setItem(storageKey, JSON.stringify(value))
    else sessionStorage.removeItem(storageKey)
  } catch {
    // The session still works in memory when the browser restricts storage.
  }
}
