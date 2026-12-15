<script setup lang="ts">
import { computed, ref } from 'vue'
import { Archive, Pencil, Plus, Search, Wheat } from '@lucide/vue'
import { api } from '../api'
import { money, plural, quantityText } from '../format'
import type { Ingredient, PantryStock } from '../types'
import { useResource } from '../useResource'
import IngredientForm from '../components/IngredientForm.vue'
import PageNotice from '../components/PageNotice.vue'
import StockForm from '../components/StockForm.vue'

const search = ref('')
const stockedOnly = ref(false)
const editingStock = ref<Ingredient | null>(null)
const editingPrice = ref<Ingredient | null>(null)
const addingIngredient = ref(false)
const feedback = ref('')
const { data, loading, error, reload } = useResource(async (signal) => {
  const [ingredients, stock] = await Promise.all([api.ingredients(signal), api.pantry(signal)])
  return { ingredients, stock }
})
const stockById = computed(() => new Map(data.value?.stock.filter((row) => Number(row.quantity) > 0).map((row) => [row.ingredient_id, row])))
const matches = computed(() => {
  const query = search.value.trim().toLocaleLowerCase('ru')
  return (data.value?.ingredients ?? []).filter((ingredient) => ingredient.name.toLocaleLowerCase('ru').includes(query)
    && (!stockedOnly.value || stockById.value.has(ingredient.id)))
})

function saveStock(value: PantryStock) {
  if (data.value) data.value = { ...data.value, stock: [...data.value.stock.filter((row) => row.ingredient_id !== value.ingredient_id), value] }
  feedback.value = 'Запас обновлён.'
  editingStock.value = null
}

function saveIngredient(value: Ingredient) {
  if (data.value) {
    const ingredients = [...data.value.ingredients.filter((item) => item.id !== value.id), value]
    ingredients.sort((a, b) => a.name.localeCompare(b.name, 'ru'))
    data.value = { ...data.value, ingredients }
  }
  if (addingIngredient.value) {
    search.value = ''
    stockedOnly.value = false
  }
  feedback.value = editingPrice.value ? 'Цена обновлена.' : 'Ингредиент добавлен.'
  editingPrice.value = null
  addingIngredient.value = false
}
</script>

<template>
  <div class="page pantry-page">
    <header class="page-heading">
      <div><h1>Запасы дома</h1><p>Храните остатки и цены. Они учитываются в списке покупок.</p></div>
      <button class="button primary" type="button" @click="addingIngredient = true"><Plus :size="19" /> Новый ингредиент</button>
    </header>
    <PageNotice v-if="loading || error" :loading="loading" :error="error" text="Загружаем запасы…" @retry="reload" />
    <template v-else-if="data">
      <div class="pantry-banner">
        <span class="pantry-banner-icon"><Archive :size="25" :stroke-width="1.6" /></span>
        <div><strong>{{ plural(stockById.size, 'продукт', 'продукта', 'продуктов') }} в запасе</strong><span>Из {{ plural(data.ingredients.length, 'ингредиента', 'ингредиентов', 'ингредиентов') }} в каталоге</span></div>
      </div>
      <div class="pantry-toolbar">
        <label class="search-input"><Search :size="19" :stroke-width="1.7" /><input v-model="search" type="search" placeholder="Найти ингредиент" aria-label="Поиск ингредиентов" /></label>
        <label class="check-option stock-filter"><input v-model="stockedOnly" type="checkbox" /> Только в наличии</label>
      </div>
      <p v-if="feedback" class="inline-success" role="status">{{ feedback }}</p>
      <div v-if="!matches.length" class="empty-state">
        <span class="empty-icon"><Wheat :size="27" :stroke-width="1.6" /></span>
        <h2>Ингредиенты не найдены</h2><p>Проверьте запрос и фильтр или добавьте новый ингредиент.</p>
      </div>
      <section v-else class="panel pantry-list" aria-label="Каталог ингредиентов">
        <ul>
          <li v-for="ingredient in matches" :key="ingredient.id" class="pantry-row">
            <div class="pantry-name">
              <span class="pantry-item-icon"><Wheat :size="19" :stroke-width="1.5" /></span>
              <div><strong>{{ ingredient.name }}</strong>
                <button type="button" class="button price-button" :aria-label="`Изменить цену: ${ingredient.name}`" @click="editingPrice = ingredient">
                  {{ ingredient.price !== null ? `${money(ingredient.price)} за ${quantityText(ingredient.price_quantity, ingredient.unit)}` : 'Указать цену' }}<Pencil :size="13" />
                </button>
              </div>
            </div>
            <span v-if="stockById.has(ingredient.id)" class="stock-badge">{{ quantityText(stockById.get(ingredient.id)!.quantity, ingredient.unit) }}</span>
            <span v-else class="muted stock-empty">Нет запаса</span>
            <button type="button" class="button small secondary stock-action" :aria-label="`Изменить запас: ${ingredient.name}`" @click="editingStock = ingredient"><Pencil :size="16" /><span>{{ stockById.has(ingredient.id) ? 'Изменить' : 'Указать' }}</span></button>
          </li>
        </ul>
      </section>
    </template>

    <IngredientForm v-if="addingIngredient || editingPrice" :ingredient="editingPrice ?? undefined" @close="addingIngredient = false; editingPrice = null" @saved="saveIngredient" />
    <StockForm v-if="editingStock" :ingredient="editingStock" :stock="stockById.get(editingStock.id)" @close="editingStock = null" @saved="saveStock" />
  </div>
</template>
