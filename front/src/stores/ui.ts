import { defineStore } from 'pinia'
import { ref } from 'vue'

export type ToastType = 'success' | 'error' | 'info'

export interface ToastItem {
  id: number
  type: ToastType
  title: string
  message?: string
}

export interface ConfirmOptions {
  title: string
  message: string
  confirmLabel?: string
  cancelLabel?: string
  danger?: boolean
}

let toastSequence = 0
let confirmResolver: ((value: boolean) => void) | null = null

export const useUiStore = defineStore('ui', () => {
  const toasts = ref<ToastItem[]>([])
  const confirmState = ref<{
    open: boolean
    options: ConfirmOptions
  }>({
    open: false,
    options: { title: '', message: '' },
  })

  function dismissToast(id: number): void {
    toasts.value = toasts.value.filter((toast) => toast.id !== id)
  }

  function notify(type: ToastType, title: string, message?: string, timeout = 4500): void {
    const id = ++toastSequence
    toasts.value.push({ id, type, title, message })
    if (timeout > 0) {
      window.setTimeout(() => dismissToast(id), timeout)
    }
  }

  function success(title: string, message?: string): void {
    notify('success', title, message)
  }

  function error(title: string, message?: string): void {
    notify('error', title, message, 6500)
  }

  function info(title: string, message?: string): void {
    notify('info', title, message)
  }

  function askConfirm(options: ConfirmOptions): Promise<boolean> {
    if (confirmResolver) {
      confirmResolver(false)
      confirmResolver = null
    }
    confirmState.value = { open: true, options }
    return new Promise<boolean>((resolve) => {
      confirmResolver = resolve
    })
  }

  function resolveConfirm(value: boolean): void {
    confirmState.value.open = false
    const resolver = confirmResolver
    confirmResolver = null
    resolver?.(value)
  }

  return {
    toasts,
    confirmState,
    notify,
    success,
    error,
    info,
    dismissToast,
    askConfirm,
    resolveConfirm,
  }
})
