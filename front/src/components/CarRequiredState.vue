<script setup lang="ts">
import { CarFront, Plus } from '@lucide/vue'

import { carDisplayName, useCarsStore } from '@/stores/cars'
import { formatKm } from '@/utils/format'

withDefaults(
  defineProps<{
    title?: string
    text?: string
  }>(),
  {
    title: 'Выберите автомобиль',
    text: 'Для этого раздела нужен конкретный автомобиль. Выберите его в списке или добавьте новый в гараже.',
  },
)

const cars = useCarsStore()
</script>

<template>
  <section class="card empty-state">
    <span class="empty-icon"><CarFront :size="28" /></span>
    <template v-if="cars.hasCars">
      <h2 class="empty-title">{{ title }}</h2>
      <p class="empty-text">{{ text }}</p>
      <div class="car-pick-list">
        <button
          v-for="car in cars.cars"
          :key="car.id"
          type="button"
          class="car-pick"
          @click="cars.selectCar(car.id)"
        >
          <span class="car-pick-icon"><CarFront :size="18" /></span>
          <span class="car-pick-text">
            <strong>{{ carDisplayName(car) }}</strong>
            <span>{{ car.year }} · {{ formatKm(car.current_odometer_km) }}</span>
          </span>
        </button>
      </div>
    </template>
    <template v-else>
      <h2 class="empty-title">Сначала добавьте автомобиль</h2>
      <p class="empty-text">
        Пробег, заправки, расходы и регламенты ведутся для конкретной машины. Создайте карточку в
        гараже — это займёт меньше минуты.
      </p>
      <RouterLink :to="{ name: 'garage' }" class="btn btn-primary">
        <Plus :size="17" />
        Перейти в гараж
      </RouterLink>
    </template>
  </section>
</template>

<style scoped>
.car-pick-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 10px;
  margin-top: 20px;
}

.car-pick {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 9px 14px 9px 10px;
  border: 1px solid var(--line-strong);
  border-radius: 13px;
  background: var(--surface);
  text-align: left;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease;
}

.car-pick:hover {
  border-color: var(--accent);
  background: #fffbf4;
}

.car-pick-icon {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.car-pick-text {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.car-pick-text strong {
  font-size: 13.5px;
  font-weight: 800;
}

.car-pick-text span {
  color: var(--muted);
  font-size: 11.5px;
}
</style>
