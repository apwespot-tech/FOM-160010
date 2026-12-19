<script setup lang="ts">
import {
  CalendarDays,
  CarFront,
  Fuel,
  Gauge,
  LayoutDashboard,
  LogOut,
  Wallet,
  Wrench,
} from '@lucide/vue'
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import AppLogo from '@/components/AppLogo.vue'
import { useAuthStore } from '@/stores/auth'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import { formatDateLong, initials, todayISO } from '@/utils/format'

interface NavItem {
  name: string
  label: string
  shortLabel: string
  icon: typeof LayoutDashboard
  requiresCar?: boolean
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const cars = useCarsStore()
const ui = useUiStore()

const navItems: NavItem[] = [
  { name: 'dashboard', label: 'Обзор', shortLabel: 'Обзор', icon: LayoutDashboard },
  { name: 'garage', label: 'Гараж', shortLabel: 'Гараж', icon: CarFront },
  { name: 'odometer', label: 'Пробег', shortLabel: 'Пробег', icon: Gauge, requiresCar: true },
  { name: 'fuel', label: 'Заправки', shortLabel: 'Заправки', icon: Fuel, requiresCar: true },
  { name: 'expenses', label: 'Расходы', shortLabel: 'Расходы', icon: Wallet },
  { name: 'maintenance', label: 'ТО и регламенты', shortLabel: 'ТО', icon: Wrench, requiresCar: true },
]

const requiresCar = computed(() => Boolean(route.meta.requiresCar))
const switcherLabel = computed(() => (requiresCar.value ? 'Автомобиль' : 'Фильтр по гаражу'))
const showAllOption = computed(() => !requiresCar.value)
const selectValue = computed(() => (cars.selectedCarId === null ? 'all' : String(cars.selectedCarId)))

const todayLabel = computed(() => {
  const raw = formatDateLong(todayISO())
  return raw.charAt(0).toUpperCase() + raw.slice(1)
})

const userInitials = computed(() => initials(auth.user?.display_name ?? ''))

function ensureCarForRoute(): void {
  if (requiresCar.value && cars.selectedCarId === null && cars.cars.length > 0) {
    cars.selectCar(cars.cars[0]?.id ?? null)
  }
}

watch(
  () => [route.name, cars.loaded, cars.cars.length, cars.selectedCarId] as const,
  () => ensureCarForRoute(),
  { immediate: true },
)

function onNavClick(item: NavItem): void {
  if (item.requiresCar && cars.selectedCarId === null && cars.cars.length > 0) {
    cars.selectCar(cars.cars[0]?.id ?? null)
  }
}

function onCarChange(event: Event): void {
  const value = (event.target as HTMLSelectElement).value
  cars.selectCar(value === 'all' ? null : Number(value))
}

async function logout(): Promise<void> {
  const confirmed = await ui.askConfirm({
    title: 'Выйти из аккаунта?',
    message: 'История автомобилей сохранится. Вы сможете вернуться, войдя с тем же email.',
    confirmLabel: 'Выйти',
    cancelLabel: 'Остаться',
  })
  if (!confirmed) return
  await auth.logout()
  cars.reset()
  await router.push({ name: 'login' })
  ui.info('Вы вышли из аккаунта')
}
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <RouterLink :to="{ name: 'dashboard' }" class="sidebar-brand" aria-label="АвтоИстория — на главную">
        <AppLogo tone="dark" />
      </RouterLink>

      <div class="sidebar-section-label">Управление</div>
      <nav class="sidebar-nav" aria-label="Основная навигация">
        <RouterLink
          v-for="item in navItems"
          :key="item.name"
          :to="{ name: item.name }"
          class="nav-link"
          :class="{ 'is-active': route.name === item.name }"
          @click="onNavClick(item)"
        >
          <component :is="item.icon" :size="19" :stroke-width="2" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="sidebar-spacer" />

      <div class="sidebar-tip">
        <span class="sidebar-tip-icon"><Wrench :size="17" /></span>
        <p>Регламенты сами подскажут, когда пора на сервис — по пробегу или по календарю.</p>
      </div>

      <div class="sidebar-user">
        <div class="sidebar-avatar">{{ userInitials }}</div>
        <div class="sidebar-user-info">
          <div class="sidebar-user-name">{{ auth.user?.display_name }}</div>
          <div class="sidebar-user-email">{{ auth.user?.email }}</div>
        </div>
        <button type="button" class="sidebar-logout" aria-label="Выйти из аккаунта" title="Выйти" @click="logout">
          <LogOut :size="18" />
        </button>
      </div>
    </aside>

    <div class="app-content">
      <header class="topbar">
        <RouterLink :to="{ name: 'dashboard' }" class="topbar-logo mobile-only">
          <AppLogo tone="light" compact />
        </RouterLink>

        <div class="car-switcher">
          <span class="car-switcher-icon"><CarFront :size="18" /></span>
          <label class="car-switcher-control">
            <span class="car-switcher-label">{{ switcherLabel }}</span>
            <select
              class="car-switcher-select"
              :value="selectValue"
              :disabled="cars.cars.length === 0"
              aria-label="Выбор автомобиля"
              @change="onCarChange"
            >
              <option v-if="showAllOption" value="all">Все автомобили</option>
              <option v-for="car in cars.cars" :key="car.id" :value="String(car.id)">
                {{ carDisplayName(car) }} · {{ car.year }}
              </option>
              <option v-if="cars.cars.length === 0" value="all">Нет автомобилей</option>
            </select>
          </label>
        </div>

        <div class="topbar-right">
          <span class="topbar-date desktop-only">
            <CalendarDays :size="16" />
            {{ todayLabel }}
          </span>
          <button type="button" class="icon-btn mobile-only topbar-logout" aria-label="Выйти" @click="logout">
            <LogOut :size="19" />
          </button>
        </div>
      </header>

      <main class="main-area">
        <RouterView v-slot="{ Component }">
          <Transition name="page" mode="out-in">
            <component :is="Component" />
          </Transition>
        </RouterView>
      </main>
    </div>

    <nav class="bottom-nav" aria-label="Мобильная навигация">
      <RouterLink
        v-for="item in navItems"
        :key="item.name"
        :to="{ name: item.name }"
        class="bottom-link"
        :class="{ 'is-active': route.name === item.name }"
        @click="onNavClick(item)"
      >
        <component :is="item.icon" :size="20" :stroke-width="2" />
        <span>{{ item.shortLabel }}</span>
      </RouterLink>
    </nav>
  </div>
</template>

<style scoped>
.app-shell {
  display: grid;
  grid-template-columns: 256px minmax(0, 1fr);
  min-height: 100vh;
}

/* Sidebar ------------------------------------------------------------- */

.sidebar {
  position: sticky;
  top: 0;
  display: flex;
  flex-direction: column;
  height: 100vh;
  padding: 26px 16px 18px;
  background:
    radial-gradient(320px 220px at 0% 0%, rgba(245, 165, 36, 0.13), transparent 70%),
    linear-gradient(180deg, #15191f 0%, #111419 100%);
  color: #fff;
  overflow-y: auto;
}

.sidebar-brand {
  display: block;
  padding: 0 8px;
  margin-bottom: 34px;
}

.sidebar-section-label {
  padding: 0 14px;
  margin-bottom: 10px;
  color: rgba(255, 255, 255, 0.34);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.nav-link {
  position: relative;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 46px;
  padding: 0 14px;
  border-radius: 12px;
  color: rgba(255, 255, 255, 0.64);
  font-size: 14.5px;
  font-weight: 650;
  transition:
    background-color 0.16s ease,
    color 0.16s ease;
}

.nav-link:hover {
  background: rgba(255, 255, 255, 0.06);
  color: #fff;
}

.nav-link.is-active {
  background: #232a33;
  color: #fff;
  font-weight: 750;
}

.nav-link.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 12px;
  bottom: 12px;
  width: 3px;
  border-radius: 0 4px 4px 0;
  background: var(--accent);
}

.nav-link.is-active svg {
  color: var(--accent);
}

.sidebar-spacer {
  flex: 1 1 auto;
  min-height: 24px;
}

.sidebar-tip {
  display: flex;
  gap: 10px;
  margin: 0 4px 16px;
  padding: 13px 12px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 14px;
  background: rgba(255, 255, 255, 0.04);
  color: rgba(255, 255, 255, 0.58);
  font-size: 11.5px;
  line-height: 1.5;
}

.sidebar-tip-icon {
  display: grid;
  place-items: center;
  width: 28px;
  height: 28px;
  flex: 0 0 auto;
  border-radius: 9px;
  background: rgba(245, 165, 36, 0.16);
  color: var(--accent);
}

.sidebar-user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 6px 0;
  border-top: 1px solid rgba(255, 255, 255, 0.09);
}

.sidebar-avatar {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  flex: 0 0 auto;
  border-radius: 12px;
  background: var(--accent);
  color: #1b1405;
  font-size: 13px;
  font-weight: 800;
}

.sidebar-user-info {
  flex: 1 1 auto;
  min-width: 0;
}

.sidebar-user-name {
  overflow: hidden;
  font-size: 13.5px;
  font-weight: 750;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-user-email {
  margin-top: 1px;
  overflow: hidden;
  color: rgba(255, 255, 255, 0.42);
  font-size: 11.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-logout {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  flex: 0 0 auto;
  padding: 0;
  border: none;
  border-radius: 10px;
  background: transparent;
  color: rgba(255, 255, 255, 0.5);
  transition:
    background-color 0.16s ease,
    color 0.16s ease;
}

.sidebar-logout:hover {
  background: rgba(255, 255, 255, 0.09);
  color: #fff;
}

/* Content area -------------------------------------------------------- */

.app-content {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: 18px;
  height: var(--header-height);
  padding: 0 32px;
  border-bottom: 1px solid rgba(21, 24, 28, 0.07);
  background: rgba(243, 240, 233, 0.86);
  backdrop-filter: blur(14px);
}

.car-switcher {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.car-switcher-icon {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  flex: 0 0 auto;
  border-radius: 12px;
  background: var(--ink);
  color: var(--accent);
}

.car-switcher-control {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.car-switcher-label {
  color: var(--muted);
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}

.car-switcher-select {
  max-width: min(360px, 46vw);
  margin-left: -2px;
  padding: 0 24px 0 0;
  border: none;
  background: transparent
    url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='15' height='15' viewBox='0 0 24 24' fill='none' stroke='%2315181c' stroke-width='2.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E")
    no-repeat right 2px center;
  color: var(--ink);
  font-size: 14.5px;
  font-weight: 800;
  letter-spacing: -0.01em;
  text-overflow: ellipsis;
  cursor: pointer;
  appearance: none;
}

.car-switcher-select:focus-visible {
  outline: 2px solid var(--accent-strong);
  outline-offset: 3px;
  border-radius: 4px;
}

.car-switcher-select:disabled {
  color: var(--muted);
  cursor: default;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-left: auto;
}

.topbar-date {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 14px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.6);
  color: var(--ink-2);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
}

.topbar-date svg {
  color: var(--accent-deep);
}

.main-area {
  flex: 1 1 auto;
  width: 100%;
  padding: 30px 32px 48px;
}

.main-area > * {
  min-width: 0;
}

.mobile-only {
  display: none;
}

/* Bottom navigation (mobile) ----------------------------------------- */

.bottom-nav {
  display: none;
}

/* Page transition ----------------------------------------------------- */

.page-enter-active,
.page-leave-active {
  transition:
    opacity 0.16s ease,
    transform 0.16s ease;
}

.page-enter-from {
  opacity: 0;
  transform: translateY(6px);
}

.page-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}

@media (max-width: 1100px) {
  .topbar {
    padding: 0 24px;
  }

  .main-area {
    padding: 24px 24px 42px;
  }
}

@media (max-width: 960px) {
  .app-shell {
    display: block;
  }

  .sidebar {
    display: none;
  }

  .topbar {
    height: 66px;
    gap: 12px;
    padding: 0 16px;
  }

  .topbar-logo {
    display: inline-flex;
    flex: 0 0 auto;
  }

  .car-switcher-icon {
    width: 36px;
    height: 36px;
    border-radius: 11px;
  }

  .car-switcher-select {
    max-width: 42vw;
    font-size: 13.5px;
  }

  .main-area {
    padding: 20px 16px 104px;
  }

  .desktop-only {
    display: none !important;
  }

  .topbar-logout {
    display: inline-grid;
  }

  .bottom-nav {
    position: fixed;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 40;
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 2px;
    padding: 7px 5px calc(7px + env(safe-area-inset-bottom));
    border-top: 1px solid rgba(255, 255, 255, 0.07);
    background: rgba(19, 22, 27, 0.97);
    backdrop-filter: blur(12px);
    box-shadow: 0 -12px 30px rgba(10, 13, 17, 0.18);
  }

  .bottom-link {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 3px;
    padding: 6px 2px;
    border-radius: 10px;
    color: rgba(255, 255, 255, 0.5);
    font-size: 10px;
    font-weight: 650;
    line-height: 1.15;
    text-align: center;
    white-space: nowrap;
  }

  .bottom-link.is-active {
    color: var(--accent);
  }
}

@media (max-width: 420px) {
  .car-switcher-icon {
    display: none;
  }

  .car-switcher-select {
    max-width: 48vw;
  }
}
</style>
