<script setup lang="ts">
import {
  BadgeCheck,
  CarFront,
  Check,
  CircleAlert,
  Gauge,
  LayoutDashboard,
  Pencil,
  Plus,
  Trash2,
} from '@lucide/vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError, getErrorMessage } from '@/api/client'
import UiModal from '@/components/UiModal.vue'
import { carDisplayName, useCarsStore } from '@/stores/cars'
import { useUiStore } from '@/stores/ui'
import type { Car } from '@/types'
import {
  formatDate,
  formatInteger,
  formatKm,
  parseNumberInput,
  todayISO,
} from '@/utils/format'
import { BODY_TYPES, FUEL_TYPES, TRANSMISSIONS } from '@/utils/labels'

interface CarFormState {
  make: string
  model: string
  year: string
  vin: string
  plate_number: string
  nickname: string
  body_type: string
  fuel_type: string
  transmission: string
  engine_volume_l: string
  power_hp: string
  tank_capacity_l: string
  color: string
  initial_odometer_km: string
  initial_odometer_date: string
}

const router = useRouter()
const cars = useCarsStore()
const ui = useUiStore()

const modalOpen = ref(false)
const editingCar = ref<Car | null>(null)
const saving = ref(false)
const deletingId = ref<number | null>(null)
const formError = ref('')
const errors = reactive<Record<string, string>>({})
const form = reactive<CarFormState>(emptyForm())

const isEditing = computed(() => editingCar.value !== null)
const modalTitle = computed(() => (isEditing.value ? 'Редактировать автомобиль' : 'Новый автомобиль'))
const modalSubtitle = computed(() =>
  isEditing.value
    ? 'Обновите характеристики — история пробега, заправок и ТО сохранится.'
    : 'Заполните карточку. Обязательные поля — марка, модель, год и начальный пробег.',
)

const carTones = ['tone-amber', 'tone-blue', 'tone-green', 'tone-violet']

function emptyForm(): CarFormState {
  return {
    make: '',
    model: '',
    year: String(new Date().getFullYear()),
    vin: '',
    plate_number: '',
    nickname: '',
    body_type: '',
    fuel_type: 'АИ-95',
    transmission: '',
    engine_volume_l: '',
    power_hp: '',
    tank_capacity_l: '',
    color: '',
    initial_odometer_km: '',
    initial_odometer_date: todayISO(),
  }
}

function clearErrors(): void {
  formError.value = ''
  for (const key of Object.keys(errors)) delete errors[key]
}

function openCreate(): void {
  editingCar.value = null
  Object.assign(form, emptyForm())
  clearErrors()
  modalOpen.value = true
}

function openEdit(car: Car): void {
  editingCar.value = car
  Object.assign(form, {
    make: car.make,
    model: car.model,
    year: String(car.year),
    vin: car.vin ?? '',
    plate_number: car.plate_number ?? '',
    nickname: car.nickname ?? '',
    body_type: car.body_type ?? '',
    fuel_type: car.fuel_type,
    transmission: car.transmission ?? '',
    engine_volume_l: car.engine_volume_l !== null ? String(car.engine_volume_l) : '',
    power_hp: car.power_hp !== null ? String(car.power_hp) : '',
    tank_capacity_l: car.tank_capacity_l !== null ? String(car.tank_capacity_l) : '',
    color: car.color ?? '',
    initial_odometer_km: '',
    initial_odometer_date: todayISO(),
  })
  clearErrors()
  modalOpen.value = true
}

function validate(): boolean {
  clearErrors()
  if (!form.make.trim()) errors.make = 'Укажите марку'
  if (!form.model.trim()) errors.model = 'Укажите модель'
  const year = Number(form.year)
  const maxYear = new Date().getFullYear() + 1
  if (!Number.isInteger(year) || year < 1886 || year > maxYear) {
    errors.year = `Год от 1886 до ${maxYear}`
  }
  if (form.vin.trim() && !/^[A-HJ-NPR-Z0-9]{17}$/i.test(form.vin.trim())) {
    errors.vin = 'VIN — 17 латинских букв и цифр (без I, O, Q)'
  }
  const engine = parseNumberInput(form.engine_volume_l)
  if (engine !== null && (engine < 0.1 || engine > 20)) errors.engine_volume_l = 'От 0,1 до 20 л'
  const power = parseNumberInput(form.power_hp)
  if (power !== null && (power < 1 || power > 3000 || !Number.isInteger(power))) {
    errors.power_hp = 'Целое число от 1 до 3000'
  }
  const tank = parseNumberInput(form.tank_capacity_l)
  if (tank !== null && (tank < 1 || tank > 500)) errors.tank_capacity_l = 'От 1 до 500 л'
  if (!isEditing.value) {
    const odo = Number(form.initial_odometer_km)
    if (form.initial_odometer_km.trim() === '' || !Number.isInteger(odo) || odo < 0 || odo > 3_000_000) {
      errors.initial_odometer_km = 'Введите целое число от 0 до 3 000 000'
    }
    if (!form.initial_odometer_date) errors.initial_odometer_date = 'Укажите дату начала учёта'
    else if (form.initial_odometer_date > todayISO()) errors.initial_odometer_date = 'Дата не может быть в будущем'
  }
  return Object.keys(errors).length === 0
}

function buildPayload(): Record<string, unknown> {
  const payload: Record<string, unknown> = {
    make: form.make.trim(),
    model: form.model.trim(),
    year: Number(form.year),
    vin: form.vin.trim() || null,
    plate_number: form.plate_number.trim() || null,
    nickname: form.nickname.trim() || null,
    body_type: form.body_type || null,
    fuel_type: form.fuel_type,
    transmission: form.transmission || null,
    engine_volume_l: parseNumberInput(form.engine_volume_l),
    power_hp: parseNumberInput(form.power_hp),
    tank_capacity_l: parseNumberInput(form.tank_capacity_l),
    color: form.color.trim() || null,
  }
  if (!isEditing.value) {
    payload.initial_odometer_km = Number(form.initial_odometer_km)
    payload.initial_odometer_date = form.initial_odometer_date
  }
  return payload
}

async function submit(): Promise<void> {
  if (!validate()) return
  saving.value = true
  try {
    if (editingCar.value) {
      await cars.updateCar(editingCar.value.id, buildPayload())
      ui.success('Автомобиль обновлён', 'Изменения сохранены в карточке.')
    } else {
      const car = await cars.createCar(buildPayload())
      ui.success('Автомобиль добавлен', `${carDisplayName(car)} готов к ведению истории.`)
    }
    modalOpen.value = false
  } catch (error) {
    if (error instanceof ApiError) {
      formError.value = error.message
      Object.assign(errors, error.fieldErrors)
    } else {
      formError.value = getErrorMessage(error)
    }
  } finally {
    saving.value = false
  }
}

async function removeCar(car: Car): Promise<void> {
  const name = carDisplayName(car)
  const confirmed = await ui.askConfirm({
    title: `Удалить «${name}»?`,
    message:
      'Вместе с автомобилем безвозвратно удалятся весь пробег, заправки, расходы, записи ТО и регламенты. Это действие нельзя отменить.',
    confirmLabel: 'Удалить автомобиль',
    danger: true,
  })
  if (!confirmed) return
  deletingId.value = car.id
  try {
    await cars.removeCar(car.id)
    ui.success('Автомобиль удалён', `История «${name}» удалена.`)
  } catch (error) {
    ui.error('Не удалось удалить автомобиль', getErrorMessage(error))
  } finally {
    deletingId.value = null
  }
}

function openDashboard(car: Car): void {
  cars.selectCar(car.id)
  router.push({ name: 'dashboard' })
}

function engineLabel(car: Car): string {
  const parts: string[] = []
  if (car.engine_volume_l !== null) parts.push(`${car.engine_volume_l.toFixed(1).replace('.', ',')} л`)
  if (car.power_hp !== null) parts.push(`${formatInteger(car.power_hp)} л.с.`)
  return parts.join(' · ') || '—'
}

function tankLabel(car: Car): string {
  return car.tank_capacity_l !== null ? `${String(car.tank_capacity_l).replace('.', ',')} л` : '—'
}

onMounted(() => {
  if (!cars.loading) void cars.refreshCars()
})
</script>

<template>
  <div class="page">
    <header class="page-head">
      <div>
        <span class="eyebrow"><CarFront :size="13" /> Гараж</span>
        <h1 class="page-title">Ваши автомобили</h1>
        <p class="page-subtitle">
          Карточки машин с характеристиками и актуальным пробегом. Выберите автомобиль, чтобы
          открыть его сводку, или добавьте новый.
        </p>
      </div>
      <div class="page-head-actions">
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus :size="18" />
          Добавить автомобиль
        </button>
      </div>
    </header>

    <div v-if="cars.loading && !cars.loaded" class="garage-grid">
      <div v-for="n in 2" :key="n" class="card car-card">
        <div class="skeleton" style="height: 150px; border-radius: 16px" />
        <div class="skeleton mt-16" style="height: 54px; width: 65%" />
        <div class="skeleton mt-16" style="height: 90px" />
      </div>
    </div>

    <section v-else-if="!cars.hasCars" class="card garage-empty">
      <div class="garage-empty-art" aria-hidden="true">
        <div class="garage-empty-ring ring-one" />
        <div class="garage-empty-ring ring-two" />
        <span class="garage-empty-icon"><CarFront :size="46" :stroke-width="1.7" /></span>
      </div>
      <span class="eyebrow">Первый шаг</span>
      <h2 class="garage-empty-title">В гараже пока пусто</h2>
      <p class="garage-empty-text">
        Добавьте автомобиль и укажите начальный пробег. После этого можно вносить заправки,
        показания одометра, расходы и регламенты — система сама посчитает расход и напомнит о ТО.
      </p>
      <button type="button" class="btn btn-primary btn-lg" @click="openCreate">
        <Plus :size="19" />
        Добавить первый автомобиль
      </button>
      <div class="garage-empty-features">
        <span><Gauge :size="15" /> Пробег и заправки</span>
        <span><BadgeCheck :size="15" /> Регламенты ТО</span>
        <span><LayoutDashboard :size="15" /> Сводка расходов</span>
      </div>
    </section>

    <section v-else class="garage-grid">
      <article
        v-for="(car, index) in cars.cars"
        :key="car.id"
        class="car-card"
        :class="[carTones[index % carTones.length], { 'is-selected': cars.selectedCarId === car.id }]"
      >
        <div class="car-hero">
          <CarFront class="car-hero-watermark" :size="170" :stroke-width="1" aria-hidden="true" />
          <div class="car-hero-top">
            <span class="car-year">{{ car.year }}</span>
            <span v-if="cars.selectedCarId === car.id" class="car-selected-badge">
              <Check :size="13" /> Активный автомобиль
            </span>
          </div>
          <div class="car-hero-name">
            <h2>{{ carDisplayName(car) }}</h2>
            <p v-if="car.nickname">{{ car.make }} {{ car.model }}</p>
            <p v-else>{{ car.body_type || 'Автомобиль' }}<template v-if="car.color"> · {{ car.color }}</template></p>
          </div>
          <div class="car-hero-meta">
            <span v-if="car.plate_number" class="car-plate">{{ car.plate_number }}</span>
            <span v-if="car.fuel_type" class="car-hero-chip">{{ car.fuel_type }}</span>
          </div>
        </div>

        <div class="car-body">
          <div class="car-odo">
            <div>
              <span class="car-odo-label">Текущий пробег</span>
              <strong class="car-odo-value">{{ formatKm(car.current_odometer_km) }}</strong>
            </div>
            <span class="car-odo-date">
              <template v-if="car.current_odometer_date">на {{ formatDate(car.current_odometer_date) }}</template>
              <template v-else>нет данных</template>
            </span>
          </div>

          <dl class="car-specs">
            <div>
              <dt>Двигатель</dt>
              <dd>{{ engineLabel(car) }}</dd>
            </div>
            <div>
              <dt>Коробка</dt>
              <dd>{{ car.transmission || '—' }}</dd>
            </div>
            <div>
              <dt>Бак</dt>
              <dd>{{ tankLabel(car) }}</dd>
            </div>
            <div>
              <dt>Учёт с</dt>
              <dd>{{ formatDate(car.history_started_at) }}</dd>
            </div>
          </dl>

          <div v-if="car.vin" class="car-vin">
            <span>VIN</span>
            <code>{{ car.vin }}</code>
          </div>

          <div class="car-actions">
            <button type="button" class="btn btn-dark grow" @click="openDashboard(car)">
              <LayoutDashboard :size="16" />
              Открыть обзор
            </button>
            <button type="button" class="icon-btn car-icon-btn" aria-label="Редактировать автомобиль" title="Редактировать" @click="openEdit(car)">
              <Pencil :size="17" />
            </button>
            <button
              type="button"
              class="icon-btn is-danger car-icon-btn"
              aria-label="Удалить автомобиль"
              title="Удалить"
              :disabled="deletingId === car.id"
              @click="removeCar(car)"
            >
              <Trash2 :size="17" />
            </button>
          </div>
        </div>
      </article>

      <button type="button" class="garage-add-tile" @click="openCreate">
        <span class="garage-add-icon"><Plus :size="24" /></span>
        <strong>Добавить ещё автомобиль</strong>
        <span>История каждой машины хранится отдельно</span>
      </button>
    </section>

    <UiModal
      v-model="modalOpen"
      :title="modalTitle"
      :subtitle="modalSubtitle"
      size="lg"
      :close-on-backdrop="!saving"
    >
      <form id="car-form" class="car-form" novalidate @submit.prevent="submit">
        <div v-if="formError" class="form-error" role="alert">
          <CircleAlert :size="17" />
          <span>{{ formError }}</span>
        </div>

        <div class="form-section">
          <h3 class="form-section-title">Основное</h3>
          <div class="form-grid">
            <div class="field">
              <label class="field-label" for="car-make">Марка <span class="req">*</span></label>
              <input id="car-make" v-model="form.make" class="input" :class="{ 'has-error': errors.make }" placeholder="Toyota" maxlength="60" />
              <span v-if="errors.make" class="field-error">{{ errors.make }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-model">Модель <span class="req">*</span></label>
              <input id="car-model" v-model="form.model" class="input" :class="{ 'has-error': errors.model }" placeholder="Camry" maxlength="60" />
              <span v-if="errors.model" class="field-error">{{ errors.model }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-year">Год выпуска <span class="req">*</span></label>
              <input id="car-year" v-model="form.year" class="input" :class="{ 'has-error': errors.year }" type="number" inputmode="numeric" min="1886" :max="new Date().getFullYear() + 1" />
              <span v-if="errors.year" class="field-error">{{ errors.year }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-nickname">Прозвище</label>
              <input id="car-nickname" v-model="form.nickname" class="input" placeholder="Например, Семейная" maxlength="60" />
              <span class="field-hint">Показывается вместо марки и модели, если заполнено</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-plate">Госномер</label>
              <input id="car-plate" v-model="form.plate_number" class="input" placeholder="А123ВС777" maxlength="24" />
            </div>
            <div class="field">
              <label class="field-label" for="car-vin">VIN</label>
              <input id="car-vin" v-model="form.vin" class="input" :class="{ 'has-error': errors.vin }" placeholder="17 символов" maxlength="17" autocapitalize="characters" />
              <span v-if="errors.vin" class="field-error">{{ errors.vin }}</span>
              <span v-else class="field-hint">Необязательно. Латиница и цифры, без I, O, Q</span>
            </div>
          </div>
        </div>

        <div class="form-section">
          <h3 class="form-section-title">Характеристики</h3>
          <div class="form-grid form-grid-3">
            <div class="field">
              <label class="field-label" for="car-body">Кузов</label>
              <select id="car-body" v-model="form.body_type" class="select">
                <option value="">Не указан</option>
                <option v-for="item in BODY_TYPES" :key="item" :value="item">{{ item }}</option>
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="car-color">Цвет</label>
              <input id="car-color" v-model="form.color" class="input" placeholder="Белый" maxlength="40" />
            </div>
            <div class="field">
              <label class="field-label" for="car-fuel">Топливо</label>
              <select id="car-fuel" v-model="form.fuel_type" class="select">
                <option v-for="item in FUEL_TYPES" :key="item" :value="item">{{ item }}</option>
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="car-transmission">Коробка передач</label>
              <select id="car-transmission" v-model="form.transmission" class="select">
                <option value="">Не указана</option>
                <option v-for="item in TRANSMISSIONS" :key="item" :value="item">{{ item }}</option>
              </select>
            </div>
            <div class="field">
              <label class="field-label" for="car-engine">Объём двигателя</label>
              <div class="input-affix">
                <input id="car-engine" v-model="form.engine_volume_l" class="input" :class="{ 'has-error': errors.engine_volume_l }" inputmode="decimal" placeholder="2,5" />
                <span class="input-affix-suffix">л</span>
              </div>
              <span v-if="errors.engine_volume_l" class="field-error">{{ errors.engine_volume_l }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-power">Мощность</label>
              <div class="input-affix">
                <input id="car-power" v-model="form.power_hp" class="input" :class="{ 'has-error': errors.power_hp }" inputmode="numeric" placeholder="200" />
                <span class="input-affix-suffix">л.с.</span>
              </div>
              <span v-if="errors.power_hp" class="field-error">{{ errors.power_hp }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-tank">Объём бака</label>
              <div class="input-affix">
                <input id="car-tank" v-model="form.tank_capacity_l" class="input" :class="{ 'has-error': errors.tank_capacity_l }" inputmode="decimal" placeholder="60" />
                <span class="input-affix-suffix">л</span>
              </div>
              <span v-if="errors.tank_capacity_l" class="field-error">{{ errors.tank_capacity_l }}</span>
            </div>
          </div>
        </div>

        <div v-if="!isEditing" class="form-section">
          <h3 class="form-section-title">Начало учёта</h3>
          <div class="form-grid">
            <div class="field">
              <label class="field-label" for="car-odo">Начальный пробег <span class="req">*</span></label>
              <div class="input-affix">
                <input id="car-odo" v-model="form.initial_odometer_km" class="input" :class="{ 'has-error': errors.initial_odometer_km }" inputmode="numeric" placeholder="Например, 84200" />
                <span class="input-affix-suffix">км</span>
              </div>
              <span v-if="errors.initial_odometer_km" class="field-error">{{ errors.initial_odometer_km }}</span>
            </div>
            <div class="field">
              <label class="field-label" for="car-odo-date">Дата начала <span class="req">*</span></label>
              <input id="car-odo-date" v-model="form.initial_odometer_date" class="input" :class="{ 'has-error': errors.initial_odometer_date }" type="date" :max="todayISO()" />
              <span v-if="errors.initial_odometer_date" class="field-error">{{ errors.initial_odometer_date }}</span>
            </div>
            <div class="span-2 notice">
              <CircleAlert :size="16" />
              <span>
                С этого показания начнётся история. Записи с более ранней датой добавить не получится;
                само значение можно будет скорректировать в разделе «Пробег».
              </span>
            </div>
          </div>
        </div>

        <div v-else class="notice">
          <CircleAlert :size="16" />
          <span>
            Начальное показание одометра не меняется здесь — используйте корректировку в разделе
            «Пробег», чтобы сохранить аудит изменений.
          </span>
        </div>
      </form>

      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="modalOpen = false">Отмена</button>
        <button type="submit" form="car-form" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Сохраняем…' : isEditing ? 'Сохранить изменения' : 'Добавить автомобиль' }}
        </button>
      </template>
    </UiModal>
  </div>
</template>

<style scoped>
.garage-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px;
  align-items: start;
}

.car-card {
  overflow: hidden;
  border: 1px solid rgba(21, 24, 28, 0.07);
  border-radius: var(--radius-xl);
  background: var(--surface);
  box-shadow: var(--shadow);
  transition:
    transform 0.18s ease,
    box-shadow 0.18s ease,
    border-color 0.18s ease;
}

.car-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 20px 44px rgba(21, 24, 28, 0.09);
}

.car-card.is-selected {
  border-color: var(--accent);
  box-shadow:
    0 0 0 3px rgba(245, 165, 36, 0.17),
    var(--shadow);
}

.car-hero {
  position: relative;
  padding: 22px 24px 20px;
  color: #fff;
  overflow: hidden;
}

.car-card.tone-amber .car-hero {
  background: linear-gradient(135deg, #1d2026 0%, #3b2c15 60%, #7a4f0c 100%);
}

.car-card.tone-blue .car-hero {
  background: linear-gradient(135deg, #161b24 0%, #1d314f 60%, #2e568f 100%);
}

.car-card.tone-green .car-hero {
  background: linear-gradient(135deg, #151d1b 0%, #1e3b33 60%, #256b54 100%);
}

.car-card.tone-violet .car-hero {
  background: linear-gradient(135deg, #191824 0%, #2f2854 60%, #554293 100%);
}

.car-hero-watermark {
  position: absolute;
  right: -14px;
  bottom: -30px;
  color: #fff;
  opacity: 0.08;
  pointer-events: none;
}

.car-hero-top {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 26px;
}

.car-year {
  display: inline-flex;
  align-items: center;
  height: 27px;
  padding: 0 10px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.08);
  color: rgba(255, 255, 255, 0.86);
  font-size: 12px;
  font-weight: 800;
}

.car-selected-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 27px;
  padding: 0 10px;
  border-radius: 999px;
  background: var(--accent);
  color: #1b1405;
  font-size: 11.5px;
  font-weight: 800;
}

.car-hero-name {
  position: relative;
}

.car-hero-name h2 {
  font-size: clamp(23px, 2.2vw, 30px);
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.12;
}

.car-hero-name p {
  margin-top: 5px;
  color: rgba(255, 255, 255, 0.62);
  font-size: 13px;
  font-weight: 600;
}

.car-hero-meta {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 18px;
}

.car-plate {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 10px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.92);
  color: var(--ink);
  font-size: 12.5px;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.car-hero-chip {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 10px;
  border-radius: 7px;
  background: rgba(255, 255, 255, 0.12);
  color: rgba(255, 255, 255, 0.86);
  font-size: 12px;
  font-weight: 700;
}

.car-body {
  padding: 20px 24px 22px;
}

.car-odo {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--line);
}

.car-odo-label {
  display: block;
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.09em;
  text-transform: uppercase;
}

.car-odo-value {
  display: block;
  margin-top: 3px;
  font-size: 25px;
  font-weight: 800;
  letter-spacing: -0.03em;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

.car-odo-date {
  color: var(--muted);
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

.car-specs {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 13px 20px;
  margin: 16px 0 0;
}

.car-specs dt {
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 700;
}

.car-specs dd {
  margin: 2px 0 0;
  font-size: 13.5px;
  font-weight: 750;
  line-height: 1.35;
}

.car-vin {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-top: 16px;
  padding: 10px 12px;
  border-radius: 11px;
  background: var(--surface-warm);
  color: var(--muted);
  font-size: 11px;
  font-weight: 800;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.car-vin code {
  color: var(--ink-2);
  font-family: ui-monospace, 'Cascadia Code', Consolas, monospace;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.car-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 18px;
}

.car-icon-btn {
  width: 42px;
  height: 42px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink-2);
}

.car-icon-btn:hover {
  background: var(--surface-warm);
}

.car-icon-btn.is-danger:hover {
  border-color: #f4c8c1;
  background: var(--red-soft);
  color: var(--red);
}

/* Empty state --------------------------------------------------------- */

.garage-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 52px 24px 46px;
  text-align: center;
}

.garage-empty-art {
  position: relative;
  display: grid;
  place-items: center;
  width: 150px;
  height: 150px;
  margin-bottom: 22px;
}

.garage-empty-ring {
  position: absolute;
  border-radius: 50%;
}

.ring-one {
  inset: 0;
  border: 1px dashed #d9d1c2;
}

.ring-two {
  inset: 22px;
  background: var(--accent-soft);
}

.garage-empty-icon {
  position: relative;
  display: grid;
  place-items: center;
  width: 74px;
  height: 74px;
  border-radius: 24px;
  background: var(--accent);
  color: #1b1405;
  box-shadow: 0 16px 34px rgba(245, 165, 36, 0.3);
}

.garage-empty-title {
  margin-top: 8px;
  font-size: 27px;
  font-weight: 800;
  letter-spacing: -0.03em;
}

.garage-empty-text {
  max-width: 560px;
  margin: 10px 0 24px;
  color: var(--muted);
  font-size: 14px;
  line-height: 1.65;
}

.garage-empty-features {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px 22px;
  flex-wrap: wrap;
  margin-top: 28px;
  padding-top: 22px;
  border-top: 1px solid var(--line);
  color: var(--muted);
  font-size: 12.5px;
  font-weight: 700;
}

.garage-empty-features span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.garage-empty-features svg {
  color: var(--accent-deep);
}

.garage-add-tile {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 200px;
  padding: 28px;
  border: 1.5px dashed #cfc7b8;
  border-radius: var(--radius-xl);
  background: rgba(255, 255, 255, 0.3);
  color: var(--muted);
  font-size: 12.5px;
  text-align: center;
  transition:
    border-color 0.16s ease,
    background-color 0.16s ease,
    transform 0.16s ease;
}

.garage-add-tile:hover {
  border-color: var(--accent);
  background: rgba(255, 255, 255, 0.7);
  transform: translateY(-2px);
}

.garage-add-icon {
  display: grid;
  place-items: center;
  width: 48px;
  height: 48px;
  margin-bottom: 6px;
  border-radius: 15px;
  background: var(--accent-soft);
  color: var(--accent-deep);
}

.garage-add-tile strong {
  color: var(--ink);
  font-size: 15px;
  font-weight: 800;
}

/* Form ----------------------------------------------------------------- */

.car-form {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.form-section-title {
  margin-bottom: 12px;
  color: var(--ink);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

@media (max-width: 1120px) {
  .garage-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .garage-add-tile {
    min-height: 140px;
  }
}

@media (max-width: 640px) {
  .car-hero,
  .car-body {
    padding-left: 18px;
    padding-right: 18px;
  }

  .form-grid-3 {
    grid-template-columns: minmax(0, 1fr);
  }

  .garage-empty {
    padding: 34px 18px 30px;
  }
}
</style>
