import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { api } from '@/api/client'
import type { Car } from '@/types'

const STORAGE_KEY = 'auto-history.selectedCar'

function readStoredSelection(): number | null {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw || raw === 'all') return null
    const parsed = Number(raw)
    return Number.isInteger(parsed) && parsed > 0 ? parsed : null
  } catch {
    return null
  }
}

function persistSelection(id: number | null): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, id === null ? 'all' : String(id))
  } catch {
    // localStorage can be unavailable in private mode; selection still works in memory.
  }
}

export const useCarsStore = defineStore('cars', () => {
  const cars = ref<Car[]>([])
  const selectedCarId = ref<number | null>(readStoredSelection())
  const loaded = ref(false)
  const loading = ref(false)

  const selectedCar = computed<Car | null>(
    () => cars.value.find((car) => car.id === selectedCarId.value) ?? null,
  )
  const hasCars = computed(() => cars.value.length > 0)
  const carCount = computed(() => cars.value.length)

  function selectCar(id: number | null): void {
    selectedCarId.value = id
    persistSelection(id)
  }

  function normalizeSelection(): void {
    if (selectedCarId.value !== null && !cars.value.some((car) => car.id === selectedCarId.value)) {
      selectCar(null)
    }
  }

  async function fetchCars(showLoader = true): Promise<void> {
    if (showLoader) loading.value = true
    try {
      cars.value = await api.get<Car[]>('/cars')
      normalizeSelection()
      loaded.value = true
    } finally {
      if (showLoader) loading.value = false
    }
  }

  async function refreshCars(): Promise<void> {
    try {
      await fetchCars(false)
    } catch {
      // A background refresh must not break the current screen.
    }
  }

  async function createCar(payload: Record<string, unknown>): Promise<Car> {
    const car = await api.post<Car>('/cars', payload)
    cars.value.unshift(car)
    loaded.value = true
    selectCar(car.id)
    return car
  }

  async function updateCar(id: number, payload: Record<string, unknown>): Promise<Car> {
    const car = await api.patch<Car>(`/cars/${id}`, payload)
    const index = cars.value.findIndex((item) => item.id === id)
    if (index !== -1) cars.value[index] = car
    return car
  }

  async function removeCar(id: number): Promise<void> {
    await api.delete(`/cars/${id}`)
    cars.value = cars.value.filter((car) => car.id !== id)
    if (selectedCarId.value === id) {
      selectCar(cars.value[0]?.id ?? null)
    }
  }

  function reset(): void {
    cars.value = []
    selectedCarId.value = null
    loaded.value = false
    loading.value = false
    try {
      window.localStorage.removeItem(STORAGE_KEY)
    } catch {
      // ignore
    }
  }

  return {
    cars,
    selectedCarId,
    selectedCar,
    hasCars,
    carCount,
    loaded,
    loading,
    selectCar,
    fetchCars,
    refreshCars,
    createCar,
    updateCar,
    removeCar,
    reset,
  }
})

export function carDisplayName(car: Pick<Car, 'make' | 'model' | 'nickname'>): string {
  return car.nickname?.trim() || `${car.make} ${car.model}`
}
