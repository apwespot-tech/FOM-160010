<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Archive, Check, Pencil, Plus, Search, Trash2, Wheat } from '@lucide/vue'
import { api, errorMessage } from '../api'
import { money, plural, quantityText, unitLabels } from '../format'
import type { Ingredient, PantryStock } from '../types'
import { useResource } from '../useResource'
import IngredientForm from '../components/IngredientForm.vue'
import PageNotice from '../components/PageNotice.vue'
import CustomSelect from '../components/CustomSelect.vue'

const search = ref('')
const activeTab = ref<'stock' | 'catalog'>('stock')
const stockedOnly = ref(false)
const categoryFilter = ref('Все категории')
const inlineStock = ref<Record<number, string>>({})
const editingPrice = ref<Ingredient | null>(null)
const addingIngredient = ref(false)
const savingStock = ref(false)
const feedback = ref('')
const formError = ref('')
const { data, loading, error, reload } = useResource(async (signal) => {
  const [ingredients, stock] = await Promise.all([api.ingredients(signal), api.pantry(signal)])
  return { ingredients, stock }
})

const stockById = computed(() => new Map(data.value?.stock.filter((row) => Number(row.quantity) > 0).map((row) => [row.ingredient_id, row])))
const categoryNames = computed(() => ['Все категории', ...new Set((data.value?.ingredients ?? []).map((item) => categoryName(item.name)))])
const categoryOptions = computed(() => categoryNames.value.map((category) => ({ value: category, label: category })))
const matches = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('ru')
  return (data.value?.ingredients ?? []).filter((ingredient) => ingredient.name.toLocaleLowerCase('ru').includes(query)
    && (!stockedOnly.value || stockById.value.has(ingredient.id))
    && (categoryFilter.value === 'Все категории' || categoryName(ingredient.name) === categoryFilter.value))
    .sort((a, b) => categoryName(a.name).localeCompare(categoryName(b.name), 'ru') || a.name.localeCompare(b.name, 'ru'))
})
const groups = computed(() => {
  const result = new Map<string, Ingredient[]>()
  for (const ingredient of matches.value) result.set(categoryName(ingredient.name), [...(result.get(categoryName(ingredient.name)) ?? []), ingredient])
  return [...result.entries()].map(([name, ingredients]) => ({ name, ingredients }))
})
const dirtyIngredients = computed(() => matches.value.filter((ingredient) => {
  const current = inlineStock.value[ingredient.id] ?? ''
  const saved = stockById.value.get(ingredient.id)?.quantity ?? ''
  return Number(current || 0) !== Number(saved || 0)
}))

watch(() => data.value?.ingredients.map((ingredient) => ingredient.id).join(','), () => {
  inlineStock.value = Object.fromEntries((data.value?.ingredients ?? []).map((ingredient) => [
    ingredient.id, stockById.value.has(ingredient.id) ? String(Number(stockById.value.get(ingredient.id)!.quantity)) : '',
  ]))
}, { immediate: true })

function categoryName(name: string): string {
  const value = name.toLocaleLowerCase('ru')
  if (/молок|йогурт|сливк|сыр|яйц/.test(value)) return 'Молочное и яйца'
  if (/куриц|лосос|рыб|говядин|мяс/.test(value)) return 'Мясо и рыба'
  if (/ягод|банан|лимон|огур|томат|помидор|шпинат|лук|морков|брокколи/.test(value)) return 'Овощи и фрукты'
  if (/нут|чечевиц|фасол|консерв/.test(value)) return 'Бакалея и консервы'
  if (/овсян|греч|рис|булгур|макарон/.test(value)) return 'Крупы и макароны'
  return 'Прочее'
}

function setStep(ingredient: Ingredient, amount: number) {
  const current = Number(inlineStock.value[ingredient.id] || 0)
  inlineStock.value[ingredient.id] = String(Math.max(0, current + amount * stockStep(ingredient)))
  void saveOneStock(ingredient)
}

function stockStep(ingredient: Ingredient): number {
  if (ingredient.unit === 'pcs') return 1
  return ingredient.unit === 'ml' ? 100 : 50
}

function saveStockOnBlur(ingredient: Ingredient, event: FocusEvent) {
  const next = event.relatedTarget as HTMLElement | null
  if (next?.closest('.stock-step, .stock-save, .stock-save-all')) return
  void saveOneStock(ingredient)
}

function applyStock(stock: PantryStock) {
  if (!data.value) return
  data.value = { ...data.value, stock: [...data.value.stock.filter((row) => row.ingredient_id !== stock.ingredient_id), ...(Number(stock.quantity) > 0 ? [stock] : [])] }
  inlineStock.value[stock.ingredient_id] = Number(stock.quantity) > 0 ? String(Number(stock.quantity)) : ''
}

async function saveOneStock(ingredient: Ingredient, raw = inlineStock.value[ingredient.id] ?? '') {
  const quantity = Number(raw || 0)
  if (!Number.isFinite(quantity) || quantity < 0) {
    formError.value = 'Количество должно быть неотрицательным числом.'
    return null
  }
  savingStock.value = true
  formError.value = ''
  try {
    const stock = await api.setStock(ingredient.id, { quantity: String(quantity), unit: ingredient.unit })
    applyStock(stock)
    feedback.value = `${ingredient.name}: запас сохранён.`
    return stock
  } catch (cause) {
    formError.value = errorMessage(cause)
    return null
  } finally {
    savingStock.value = false
  }
}

async function saveAllStock() {
  if (!data.value || savingStock.value) return
  const pending = dirtyIngredients.value.map((ingredient) => ({ ingredient, amount: inlineStock.value[ingredient.id] ?? '' }))
  if (!pending.length) return
  if (pending.some(({ amount }) => !Number.isFinite(Number(amount || 0)) || Number(amount || 0) < 0)) {
    formError.value = 'Проверьте количества. Они должны быть неотрицательными числами.'
    return
  }
  savingStock.value = true
  formError.value = ''
  try {
    const saved = await Promise.all(pending.map(({ ingredient, amount }) => {
      const quantity = Number(amount || 0)
      return api.setStock(ingredient.id, { quantity: String(quantity), unit: ingredient.unit })
    }))
    for (const stock of saved) applyStock(stock)
    feedback.value = `Сохранено позиций: ${saved.length}.`
  } catch (cause) {
    formError.value = errorMessage(cause)
  } finally {
    savingStock.value = false
  }
}

function saveIngredient(value: Ingredient) {
  if (data.value) {
    const ingredients = [...data.value.ingredients.filter((item) => item.id !== value.id), value]
    ingredients.sort((a, b) => a.name.localeCompare(b.name, 'ru'))
    data.value = { ...data.value, ingredients }
  }
  feedback.value = editingPrice.value ? 'Цена упаковки обновлена.' : 'Ингредиент добавлен.'
  editingPrice.value = null
  addingIngredient.value = false
}

async function deleteIngredient(ingredient: Ingredient) {
  if (!window.confirm(`Удалить «${ingredient.name}» из каталога и запасов?`)) return
  formError.value = ''
  feedback.value = ''
  try {
    await api.deleteIngredient(ingredient.id)
    if (data.value) {
      data.value = {
        ingredients: data.value.ingredients.filter((item) => item.id !== ingredient.id),
        stock: data.value.stock.filter((item) => item.ingredient_id !== ingredient.id),
      }
    }
    feedback.value = `Ингредиент «${ingredient.name}» удалён.`
  } catch (cause) {
    formError.value = errorMessage(cause)
  }
}

function normalizedUnitPrice(ingredient: Ingredient): string | null {
  if (ingredient.price === null) return null
  const scale = ingredient.unit === 'pcs' ? 1 : 1000
  return money(Number(ingredient.price) * scale / Number(ingredient.price_quantity))
}

function stockPackages(ingredient: Ingredient): string {
  const quantity = Number(stockById.value.get(ingredient.id)?.quantity ?? 0)
  if (!quantity) return '—'
  return `${new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 3 }).format(quantity / Number(ingredient.price_quantity))} уп.`
}
</script>

<template>
  <div class="page pantry-page">
    <header class="page-heading">
      <div><h1>Запасы дома</h1><p>{{ activeTab === 'stock' ? 'Домашние остатки уменьшают потребность в покупках.' : 'Цены и размеры упаковок используются для оценки стоимости списка покупок.' }}</p></div>
      <button v-if="activeTab === 'catalog'" class="button primary" type="button" @click="addingIngredient = true"><Plus :size="19" /> Новый ингредиент</button>
    </header>
    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем запасы…" @retry="reload" />
    <template v-else-if="data">
      <div class="pantry-tabs" role="tablist" aria-label="Запасы и цены">
        <button id="tab-stock" role="tab" type="button" :aria-selected="activeTab === 'stock'" @click="activeTab = 'stock'">Запасы</button>
        <button id="tab-catalog" role="tab" type="button" :aria-selected="activeTab === 'catalog'" @click="activeTab = 'catalog'">Каталог и цены</button>
      </div>
      <div v-if="activeTab === 'stock' && stockById.size" class="pantry-banner">
        <span class="pantry-banner-icon"><Archive :size="25" :stroke-width="1.6" /></span>
        <div><strong>{{ plural(stockById.size, 'продукт', 'продукта', 'продуктов') }} в запасе</strong><span>Из {{ plural(data.ingredients.length, 'ингредиента', 'ингредиентов', 'ингредиентов') }} в каталоге</span></div>
      </div>
      <div class="pantry-toolbar">
        <label class="search-input"><Search :size="19" :stroke-width="1.7" /><input v-model="search" type="search" placeholder="Найти ингредиент" aria-label="Поиск ингредиентов" /></label>
        <button v-if="activeTab === 'stock'" type="button" class="stock-filter-toggle" role="checkbox" :aria-checked="stockedOnly" @click="stockedOnly = !stockedOnly"><span class="filter-check" aria-hidden="true"><Check v-if="stockedOnly" :size="15" /></span> Только в наличии</button>
        <div class="category-filter"><span>Категория</span><CustomSelect v-model="categoryFilter" :options="categoryOptions" label="Фильтр по категории" /></div>
        <button v-if="activeTab === 'stock' && dirtyIngredients.length" type="button" class="button secondary stock-save-all" :disabled="savingStock" @click="saveAllStock"><Check :size="17" /> Сохранить изменения ({{ dirtyIngredients.length }})</button>
      </div>
      <p v-if="feedback" class="inline-success" role="status">{{ feedback }}</p>
      <p v-if="formError" class="error-message" role="alert">{{ formError }}</p>
      <div v-if="activeTab === 'stock' && data.ingredients.length && stockById.size === 0" class="pantry-empty-hint"><Wheat :size="19" /><span>Пока нет продуктов в запасе. Укажите остаток ниже, чтобы уменьшить список покупок.</span></div>
      <div v-if="!matches.length" class="empty-state">
        <span class="empty-icon"><Wheat :size="27" :stroke-width="1.6" /></span>
        <h2>Ингредиенты не найдены</h2><p>Проверьте запрос и фильтр или добавьте новый ингредиент.</p>
      </div>
      <section v-else class="panel pantry-list" :aria-label="activeTab === 'stock' ? 'Запасы ингредиентов' : 'Каталог и цены'">
        <div class="pantry-table-head" role="row" :class="`pantry-head-${activeTab}`">
          <template v-if="activeTab === 'stock'"><span>Название</span><span>Остаток</span><span>В упаковках</span><span aria-hidden="true"></span></template>
          <template v-else><span>Ингредиент</span><span>Цена и размер упаковки</span><span>Действия</span></template>
        </div>
        <section v-for="group in groups" :key="group.name" class="pantry-category">
          <h2>{{ group.name }} <span>{{ group.ingredients.length }}</span></h2>
          <ul>
            <li v-for="ingredient in group.ingredients" :key="ingredient.id" class="pantry-row" :class="`pantry-row-${activeTab}`">
              <div class="pantry-name"><div><strong>{{ ingredient.name }}</strong></div></div>
              <div v-if="activeTab === 'catalog'" class="pantry-price-copy">
                <strong class="pantry-price-value">{{ ingredient.price !== null ? `${money(ingredient.price)} за ${quantityText(ingredient.price_quantity, ingredient.unit)}` : 'Цена не указана' }}</strong>
                <span v-if="normalizedUnitPrice(ingredient)" class="muted">{{ normalizedUnitPrice(ingredient) }} за {{ ingredient.unit === 'pcs' ? 'шт.' : ingredient.unit === 'g' ? 'кг' : 'л' }}</span>
              </div>
              <div v-if="activeTab === 'stock'" class="pantry-inline-stock">
                <button class="icon-button stock-step" type="button" :aria-label="`Уменьшить запас ${ingredient.name}`" :disabled="savingStock" @click="setStep(ingredient, -1)">−</button>
                <input v-model="inlineStock[ingredient.id]" type="number" min="0" :step="stockStep(ingredient)" inputmode="decimal" :aria-label="`Запас ${ingredient.name} в ${unitLabels[ingredient.unit]}`" placeholder="0" :disabled="savingStock" @keydown.enter.prevent="saveOneStock(ingredient)" @blur="saveStockOnBlur(ingredient, $event)" />
                <span>{{ unitLabels[ingredient.unit] }}</span>
                <button class="icon-button stock-step" type="button" :aria-label="`Увеличить запас ${ingredient.name}`" :disabled="savingStock" @click="setStep(ingredient, 1)">+</button>
              </div>
              <span v-if="activeTab === 'stock'" class="pantry-package-count">{{ stockPackages(ingredient) }}</span>
              <div v-if="activeTab === 'stock'" class="pantry-stock-actions">
                <button v-if="dirtyIngredients.some((item) => item.id === ingredient.id)" type="button" class="button small secondary stock-save" :disabled="savingStock" :aria-label="`Сохранить запас ${ingredient.name}`" @click="saveOneStock(ingredient)"><Check :size="17" /><span>Сохранить</span></button>
              </div>
              <div v-else class="pantry-catalog-actions">
                <button type="button" class="button small secondary stock-action" :aria-label="`Изменить цену и упаковку: ${ingredient.name}`" @click="editingPrice = ingredient"><Pencil :size="17" /><span>Изменить</span></button>
                <button type="button" class="icon-button pantry-delete" :aria-label="`Удалить ${ingredient.name}`" title="Удалить ингредиент" @click="deleteIngredient(ingredient)"><Trash2 :size="17" /></button>
              </div>
            </li>
          </ul>
        </section>
      </section>
    </template>

    <IngredientForm v-if="addingIngredient || editingPrice" :ingredient="editingPrice ?? undefined" @close="addingIngredient = false; editingPrice = null" @saved="saveIngredient" />
  </div>
</template>
