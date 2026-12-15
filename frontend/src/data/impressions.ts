
import { ref, watch } from 'vue'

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

const defaultImpressions: Impression[] = [
  {
    id: 1,
    title: 'Санторини — навсегда в сердце',
    category: 'Путешествия',
    date: '12 июн 2026',
    image: 'https://images.unsplash.com/photo-1533105079780-92b9be482077?w=1000',
    size: 'large',
    description: '',
    isFavorite: false
  },
  {
    id: 2,
    title: '«Нормальные люди»',
    category: 'Книги',
    date: '8 июн 2026',
    image: 'https://images.unsplash.com/photo-1519682337058-a94d519337bc?w=700',
    size: 'small',
    description: '',
    isFavorite: false
  },
  {
    id: 3,
    title: 'Концерт, который запомнится',
    category: 'События',
    date: '3 июн 2026',
    image: 'https://images.unsplash.com/photo-1501386761578-eac5c94b800a?w=900',
    size: 'medium',
    description: '',
    isFavorite: false
  },
  {
    id: 4,
    title: 'Прогулка по городу',
    category: 'Города',
    date: '28 мая 2026',
    image: 'https://images.unsplash.com/photo-1519501025264-65ba15a82390?w=700',
    size: 'small',
    description: '',
    isFavorite: false
  },
  {
    id: 5,
    title: 'Выходные за городом',
    category: 'Путешествия',
    date: '19 мая 2026',
    image: 'https://images.unsplash.com/photo-1470770841072-f978cf4d019e?w=700',
    size: 'small',
    description: '',
    isFavorite: false
  },
]

const STORAGE_KEY = 'impressions-collection'

function loadImpressions(): Impression[] {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)

    if (saved !== null) {
      return JSON.parse(saved) as Impression[]
    }
  } catch (error) {
    console.error('Не удалось загрузить впечатления:', error)
  }

  return defaultImpressions
}

export const impressions = ref<Impression[]>(loadImpressions())

watch(
  impressions,
  (newImpressions) => {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify(newImpressions)
      )
    } catch (error) {
      console.error('Не удалось сохранить впечатления:', error)
    }
  },
  { deep: true }
)
