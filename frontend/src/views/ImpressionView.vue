
<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { impressions, categories, loadImpressions } from '../data/impressions'
import { getCategories, updateImpression, deleteImpression as deleteImpressionFromApi } from '../api/impressions'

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


async function saveChanges() {
  if (!impression.value || !editForm.value.title.trim()) return

  try {
    const apiCategories = await getCategories()

    const selectedCategory = apiCategories.find(
      (category) => category.name === editForm.value.category
    )

    if (!selectedCategory) {
      throw new Error('Категория не найдена')
    }

    await updateImpression(impression.value.id, {
      title: editForm.value.title.trim(),
      description: editForm.value.description.trim(),
      date: editForm.value.date,
      image: impression.value.image,
      size: impression.value.size,
      is_favorite: impression.value.isFavorite,
      category_id: selectedCategory.id,
    })

    await loadImpressions()

    isEditMode.value = false
  } catch (error) {
    console.error('Не удалось сохранить изменения:', error)
    alert('Не удалось сохранить изменения. Попробуй ещё раз.')
  }
}

async function deleteImpression() {
  if (!impression.value) return

  const confirmed = window.confirm(
    'Ты действительно хочешь удалить это впечатление?'
  )

  if (!confirmed) return

  try {
    await deleteImpressionFromApi(impression.value.id)
    await loadImpressions()
    router.push('/')
  } catch (error) {
    console.error('Не удалось удалить впечатление:', error)
    alert('Не удалось удалить впечатление. Попробуй ещё раз.')
  }
}

</script>

<template>
  <div>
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
  </div>
</template>
