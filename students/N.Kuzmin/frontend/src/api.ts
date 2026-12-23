import { session, setSession } from './session'
import type {
  CustomShoppingItem,
  EntryInput,
  Ingredient,
  IngredientInput,
  ModelStatus,
  PantryStock,
  RecipeDetails,
  RecipeInput,
  RecipeSummary,
  Session,
  ShoppingList,
  StockInput,
  SuggestionEstimate,
  User,
  WeekPlan,
  WeekSettingsData,
} from './types'

export class ApiError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message)
  }
}

const fallbackMessages: Record<number, string> = {
  400: 'Проверьте введённые данные.',
  401: 'Сессия истекла. Войдите снова.',
  403: 'У вас нет доступа к этому действию.',
  404: 'Запись не найдена.',
  409: 'Запись уже существует или была изменена. Обновите страницу и попробуйте снова.',
  422: 'Проверьте заполненные поля и единицы измерения.',
  429: 'Слишком много запросов. Попробуйте чуть позже.',
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE'
  body?: unknown
  signal?: AbortSignal
  anonymous?: boolean
  anonymousMessage?: string
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const token = options.anonymous ? undefined : session.value?.token
  const headers = new Headers({ Accept: 'application/json' })
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (options.body !== undefined) headers.set('Content-Type', 'application/json')

  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    })
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError(0, 'Не удалось связаться с сервером. Проверьте подключение и повторите попытку.')
  }

  if (response.ok) return response.status === 204 ? undefined as T : await response.json() as T
  if (response.status === 401 && token && token === session.value?.token) setSession(null)

  const payload = await response.json().catch(() => null)
  const detail = payload?.detail
  const localMessage = typeof detail === 'string' && /[А-Яа-яЁё]/.test(detail) ? detail : null
  const anonymousMessage = [401, 409].includes(response.status) ? options.anonymousMessage : undefined
  throw new ApiError(response.status, localMessage ?? anonymousMessage ?? fallbackMessages[response.status]
    ?? 'Сервис временно недоступен. Попробуйте ещё раз.')
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'Что-то пошло не так. Попробуйте ещё раз.'
}

export const api = {
  authenticate(mode: 'login' | 'register', email: string, password: string) {
    return request<Session>(`/auth/${mode}`, {
      method: 'POST',
      body: { email, password },
      anonymous: true,
      anonymousMessage: mode === 'login' ? 'Проверьте почту и пароль.' : 'Эта почта уже зарегистрирована.',
    })
  },
  logout() {
    return request<void>('/auth/logout', { method: 'POST' })
  },
  me() {
    return request<User>('/auth/me')
  },
  setHousehold(household_size: number) {
    return request<User>('/auth/household', { method: 'PUT', body: { household_size } })
  },
  ingredients(signal?: AbortSignal) {
    return request<Ingredient[]>('/ingredients', { signal })
  },
  createIngredient(body: IngredientInput) {
    return request<Ingredient>('/ingredients', { method: 'POST', body })
  },
  setPrice(id: number, body: Pick<IngredientInput, 'price' | 'price_quantity'>) {
    return request<Ingredient>(`/ingredients/${id}`, { method: 'PATCH', body })
  },
  deleteIngredient(id: number) {
    return request<void>(`/ingredients/${id}`, { method: 'DELETE' })
  },
  pantry(signal?: AbortSignal) {
    return request<PantryStock[]>('/pantry', { signal })
  },
  setStock(id: number, body: StockInput) {
    return request<PantryStock>(`/pantry/${id}`, { method: 'PUT', body })
  },
  recipes(params: URLSearchParams, signal?: AbortSignal) {
    return request<RecipeSummary[]>(`/recipes?${params}`, { signal })
  },
  recipe(id: string | number, signal?: AbortSignal) {
    return request<RecipeDetails>(`/recipes/${encodeURIComponent(id)}`, { signal })
  },
  createRecipe(body: RecipeInput) {
    return request<RecipeDetails>('/recipes', { method: 'POST', body })
  },
  updateRecipe(id: string | number, body: RecipeInput) {
    return request<RecipeDetails>(`/recipes/${encodeURIComponent(id)}`, { method: 'PUT', body })
  },
  deleteRecipe(id: string | number) {
    return request<void>(`/recipes/${encodeURIComponent(id)}`, { method: 'DELETE' })
  },
  week(start: string, signal?: AbortSignal) {
    return request<WeekPlan>(`/weeks/${start}`, { signal })
  },
  setWeek(start: string, body: WeekSettingsData) {
    return request<WeekPlan>(`/weeks/${start}/settings`, { method: 'PUT', body })
  },
  setEntry(start: string, { date, meal, recipe_id, servings }: EntryInput) {
    return request<WeekPlan>(`/weeks/${start}/entries/${date}/${meal}`, {
      method: 'PUT', body: { recipe_id, servings },
    })
  },
  removeEntry(start: string, date: string, meal: string) {
    return request<WeekPlan>(`/weeks/${start}/entries/${date}/${meal}`, { method: 'DELETE' })
  },
  moveEntry(start: string, date: string, meal: string, targetDate: string, targetMeal: string) {
    return request<WeekPlan>(`/weeks/${start}/entries/${date}/${meal}/move`, {
      method: 'POST', body: { target_date: targetDate, target_meal: targetMeal },
    })
  },
  setCooked(start: string, date: string, meal: string, cooked: boolean) {
    return request<WeekPlan>(`/weeks/${start}/entries/${date}/${meal}/cooked`, {
      method: 'PUT', body: { cooked },
    })
  },
  modelStatus(signal?: AbortSignal) {
    return request<ModelStatus>('/agent/status', { signal })
  },
  addEntries(start: string, entries: EntryInput[], suggestion?: SuggestionEstimate) {
    return request<WeekPlan>(`/weeks/${start}/entries/batch`, { method: 'POST', body: { entries, suggestion } })
  },
  shopping(start: string, signal?: AbortSignal) {
    return request<ShoppingList>(`/weeks/${start}/shopping`, { signal })
  },
  addCustomItem(start: string, name: string) {
    return request<CustomShoppingItem>(`/weeks/${start}/shopping/custom-items`, { method: 'POST', body: { name } })
  },
  checkCustomItem(start: string, id: number, checked: boolean) {
    return request<CustomShoppingItem>(`/weeks/${start}/shopping/custom-items/${id}`, { method: 'PATCH', body: { checked } })
  },
  removeCustomItem(start: string, id: number) {
    return request<void>(`/weeks/${start}/shopping/custom-items/${id}`, { method: 'DELETE' })
  },
  setPurchased(start: string, ingredientId: number, purchased: boolean) {
    return request<ShoppingList>(`/weeks/${start}/shopping/${ingredientId}`, {
      method: 'PUT', body: { purchased },
    })
  },
}
