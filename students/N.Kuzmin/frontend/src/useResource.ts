import { onScopeDispose, ref, shallowRef, watchEffect } from 'vue'
import { errorMessage } from './api'

export function useResource<T>(load: (signal: AbortSignal) => Promise<T>) {
  const data = shallowRef<T | null>(null)
  const loading = ref(true)
  const error = ref('')
  let request: AbortController | undefined

  async function reload() {
    request?.abort()
    const controller = new AbortController()
    request = controller
    loading.value = true
    error.value = ''

    try {
      const result = await load(controller.signal)
      if (!controller.signal.aborted) data.value = result
    } catch (cause) {
      if (!controller.signal.aborted) error.value = errorMessage(cause)
    } finally {
      if (!controller.signal.aborted) loading.value = false
    }
  }

  watchEffect(() => void reload())
  onScopeDispose(() => request?.abort())

  return { data, loading, error, reload }
}
