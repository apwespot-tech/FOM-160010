import { ref } from 'vue'
import {
  getCategories,
  getImpressions,
  type ApiImpression,
} from '../api/impressions'

export interface Impression {
  id: number
  title: string
  category: string
  date: string
  image: string | null
  size: 'large' | 'medium' | 'small'
  description: string
  isFavorite: boolean
}

export const categories = [
  'Все',
  'Путешествия',
  'Книги',
  'Фильмы',
  'Города',
  'События',
  'Другое',
]

export const impressions = ref<Impression[]>([])

function formatDate(date: string): string {
  const [year, month, day] = date.split('-')

  const months = [
    'янв', 'фев', 'мар', 'апр', 'май', 'июн',
    'июл', 'авг', 'сен', 'окт', 'ноя', 'дек',
  ]

  return `${Number(day)} ${months[Number(month) - 1]} ${year}`
}

function mapImpression(
  item: ApiImpression,
  categoryNames: Map<number, string>
): Impression {
  return {
    id: item.id,
    title: item.title,
    category: categoryNames.get(item.category_id) ?? 'Другое',
    date: formatDate(item.date),
    image: item.image,
    size: item.size,
    description: item.description,
    isFavorite: item.is_favorite,
  }
}

export async function loadImpressions(): Promise<void> {
  const [apiCategories, apiImpressions] = await Promise.all([
    getCategories(),
    getImpressions(),
  ])

  const categoryNames = new Map(
    apiCategories.map((category) => [category.id, category.name])
  )

  impressions.value = apiImpressions.map((item) =>
    mapImpression(item, categoryNames)
  )
}
