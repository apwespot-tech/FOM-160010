
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { impressions, categories } from '../data/impressions'

function getWordForm(
  count: number,
  one: string,
  few: string,
  many: string
): string {
  const lastTwoDigits = count % 100
  const lastDigit = count % 10

  if (lastTwoDigits >= 11 && lastTwoDigits <= 14) return many
  if (lastDigit === 1) return one
  if (lastDigit >= 2 && lastDigit <= 4) return few

  return many
}

const route = useRoute()
const router = useRouter()

const isEditMode = ref(false)
const editedImage = ref('')

const editForm = ref({
  title: '',
  category: '',
  date: '',
  description: '',
})

const impression = computed(() => {
  return impressions.value.find(
    (item) => item.id === Number(route.params.id)
  )
})

function goBack() {
  router.push('/')
}

function formatDateForInput(date: string) {
  const months: Record<string, string> = {
    'янв': '01',
    'фев': '02',
    'мар': '03',
    'апр': '04',
    'май': '05',
    'июн': '06',
    'июл': '07',
    'авг': '08',
    'сен': '09',
    'окт': '10',
    'ноя': '11',
    'дек': '12',
  }

  const parts = date.toLowerCase().split(' ')
  if (parts.length !== 3) return ''

  const [day, month, year] = parts
  const monthNumber = months[month]

  if (!monthNumber) return ''

  return `${year}-${monthNumber}-${day.padStart(2, '0')}`
}

function startEditing() {
  if (!impression.value) return

  editForm.value = {
    title: impression.value.title,
    category: impression.value.category,
    date: formatDateForInput(impression.value.date),
    description: impression.value.description,
  }

  editedImage.value = impression.value.image || ''
  isEditMode.value = true
}

function handleEditImage(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]

  if (file) {
    if (editedImage.value.startsWith('blob:')) {
      URL.revokeObjectURL(editedImage.value)
    }

    editedImage.value = URL.createObjectURL(file)
  }
}

function saveChanges() {
  if (!impression.value || !editForm.value.title.trim()) return

  if (editedImage.value.startsWith('blob:') &&
      impression.value.image?.startsWith('blob:')) {
    URL.revokeObjectURL(impression.value.image)
  }

  impression.value.title = editForm.value.title.trim()
  impression.value.category = editForm.value.category
  impression.value.date = new Date(
    `${editForm.value.date}T12:00:00`
  ).toLocaleDateString('ru-RU', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
  impression.value.description = editForm.value.description.trim()
  impression.value.image = editedImage.value || null

  isEditMode.value = false
}

function deleteImpression() {
  if (!impression.value) return

  const confirmed = window.confirm(
    'Ты действительно хочешь удалить это впечатление?'
  )

  if (!confirmed) return

  impressions.value = impressions.value.filter(
    (item) => item.id !== impression.value?.id
  )

  router.push('/')
}
</script>

<template>
  <div class="app">
    <aside class="sidebar">
      <div class="brand">
        <span class="brand-symbol">✳</span>
        <span>Коллекционер<br />впечатлений</span>
      </div>

      <nav class="navigation">
        <a class="nav-item active" href="#" @click.prevent="goBack">
          <span>⌂</span> Главная
        </a>
        <a class="nav-item" href="#">
          <span>♡</span> Избранное
        </a>
        <a class="nav-item" href="#">
          <span>▥</span> Статистика
        </a>
        <a class="nav-item" href="#">
          <span>⚙</span> Настройки
        </a>
      </nav>

      <div class="sidebar-collection">
        <div class="collection-image"></div>
        <p>Собрано</p>
        <strong>{{ impressions.length }}</strong>
        <span>{{ getWordForm(impressions.length, 'впечатление', 'впечатления', 'впечатлений') }}</span>
      </div>

      <div class="profile">
        <div class="avatar">D</div>
        <span>Мой профиль</span>
        <span class="profile-arrow">⌄</span>
      </div>
    </aside>

    <main class="main-content detail-content">
      <template v-if="impression">
        <header class="topbar detail-topbar">
          <button class="back-button" @click="goBack">
            ← <span>К коллекции</span>
          </button>

          <div class="detail-actions">
            <button class="edit-button" @click="startEditing">
              Редактировать
            </button>
            <button class="delete-button" @click="deleteImpression">
              Удалить
            </button>
          </div>
        </header>

        <section class="detail-page">
        <div class="detail-layout">
            <div class="detail-visual">
            <div
                v-if="impression.image"
                class="detail-image"
                :style="{ backgroundImage: `url(${impression.image})` }"
            ></div>

            <div v-else class="detail-image detail-no-image">
                <span>✳</span>
                <p>Фотография не добавлена</p>
            </div>
            </div>

            <div class="detail-info">
            <div class="detail-heading">
                <p class="eyebrow">{{ impression.category }}</p>
                <h1>{{ impression.title }}</h1>
                <p class="detail-date">{{ impression.date }}</p>
            </div>

            <section class="detail-description">
                <p class="eyebrow">ТВОЯ ИСТОРИЯ</p>
                <h2>Об этом моменте</h2>

                <p v-if="impression.description">
                {{ impression.description }}
                </p>

                <p v-else class="detail-empty-description">
                Пока здесь нет описания. Ты можешь дополнить это впечатление позже.
                </p>
            </section>
            </div>
        </div>
        </section>

        <footer class="footer">
          <span>КОЛЛЕКЦИОНЕР ВПЕЧАТЛЕНИЙ</span>
          <span>Твоя история — в твоих моментах.</span>
        </footer>

        <div
          v-if="isEditMode"
          class="modal-overlay"
          @click.self="isEditMode = false"
        >
          <form class="impression-form" @submit.prevent="saveChanges">
            <div class="form-header">
              <div>
                <p class="eyebrow">ТВОЯ КОЛЛЕКЦИЯ</p>
                <h2>Редактировать впечатление</h2>
              </div>

              <button
                type="button"
                class="close-button"
                @click="isEditMode = false"
              >
                ×
              </button>
            </div>

            <label class="upload-area">
              <img
                v-if="editedImage"
                :src="editedImage"
                alt="Фотография впечатления"
              />

              <template v-else>
                <span class="upload-icon">＋</span>
                <strong>Добавь фотографию</strong>
                <span>Нажми, чтобы выбрать изображение</span>
              </template>

              <input
                type="file"
                accept="image/*"
                @change="handleEditImage"
                hidden
              />
            </label>

            <label class="form-label">
              Название впечатления *
              <input
                v-model="editForm.title"
                type="text"
                required
                maxlength="100"
              />
            </label>

            <div class="form-row">
              <label class="form-label">
                Категория
                <select v-model="editForm.category">
                  <option
                    v-for="category in categories.slice(1)"
                    :key="category"
                  >
                    {{ category }}
                  </option>
                </select>
              </label>

              <label class="form-label">
                Дата
                <input
                  v-model="editForm.date"
                  type="date"
                  required
                />
              </label>
            </div>

            <label class="form-label">
              Описание
              <textarea
                v-model="editForm.description"
                placeholder="Расскажи, что особенно запомнилось..."
                rows="3"
              ></textarea>
            </label>

            <div class="form-actions">
              <button
                type="button"
                class="cancel-button"
                @click="isEditMode = false"
              >
                Отмена
              </button>

              <button type="submit" class="add-button">
                Сохранить изменения
              </button>
            </div>
          </form>
        </div>
      </template>

      <section v-else class="detail-not-found">
        <p class="eyebrow">ТВОЯ КОЛЛЕКЦИЯ</p>
        <h1>Впечатление не найдено</h1>
        <p>
          Возможно, запись была удалена или больше не существует.
        </p>
        <button class="add-button" @click="goBack">
          Вернуться к коллекции
        </button>
      </section>
    </main>
  </div>
</template>
