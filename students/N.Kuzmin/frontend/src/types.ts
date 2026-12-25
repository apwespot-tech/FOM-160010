export type Unit = 'g' | 'kg' | 'ml' | 'l' | 'pcs'
export type BaseUnit = 'g' | 'ml' | 'pcs'
export type Meal = 'breakfast' | 'lunch' | 'dinner'
export type Diet = 'any' | 'vegetarian' | 'vegan'
export type DecimalString = string

export interface User {
  id: number
  email: string
  household_size: number
}

export interface Session {
  token: string
  user: User
}

export interface IngredientInput {
  name: string
  unit: BaseUnit
  price: DecimalString | null
  price_quantity: DecimalString
  kcal: DecimalString | null
  protein: DecimalString | null
  fat: DecimalString | null
  carbs: DecimalString | null
}

export interface Ingredient extends IngredientInput {
  id: number
}

export interface StockInput {
  quantity: DecimalString
  unit: Unit
}

export interface PantryStock extends StockInput {
  ingredient_id: number
  unit: BaseUnit
}

export interface RecipeIngredientInput extends StockInput {
  ingredient_id: number
}

export interface RecipeInput {
  title: string
  description: string
  meal: Meal
  diet: Diet
  minutes: number
  servings: number
  instructions: string[]
  ingredients: RecipeIngredientInput[]
}

export interface RecipeSummary extends Omit<RecipeInput, 'instructions' | 'ingredients'> {
  id: number
  cover: string | null
  kcal_per_serving: DecimalString | null
  estimated_cost_per_serving: DecimalString | null
  ingredient_ids: number[]
  ingredient_quantities: Record<number, DecimalString>
}

export interface RecipeDetails extends RecipeSummary {
  instructions: string[]
  ingredients: (RecipeIngredientInput & { name: string })[]
}

export interface EntryInput {
  date: string
  meal: Meal
  recipe_id: number
  servings: number
}

export interface MenuEntry extends Omit<EntryInput, 'recipe_id'> {
  id: number
  recipe: RecipeSummary
  cooked: boolean
}

export interface WeekSettingsData {
  budget: DecimalString | null
  diet: Diet
  excluded_ingredient_ids: number[]
  household_size?: number
}

export interface Nutrition {
  kcal: DecimalString
  protein: DecimalString
  fat: DecimalString
  carbs: DecimalString
  complete: boolean
}

export interface WeekPlan extends WeekSettingsData {
  week_start: string
  entries: MenuEntry[]
  nutrition: Nutrition
  daily_nutrition: Record<string, Nutrition>
  violations: { entry_id: number; reason: 'diet' | 'ingredient' }[]
}

export interface ShoppingItem {
  ingredient_id: number
  name: string
  unit: BaseUnit
  required: DecimalString
  in_pantry: DecimalString
  to_buy: DecimalString
  purchased_quantity: DecimalString
  purchased: boolean
  remaining: DecimalString
  estimated_cost: DecimalString | null
  remaining_cost: DecimalString | null
  package_count: number
  package_quantity: DecimalString
  package_cost: DecimalString | null
  remaining_package_count: number
  purchased_package_count: number
  purchased_cost: DecimalString | null
  purchased_unpriced: boolean
  sources: { recipe_title: string; servings: number; quantity: DecimalString }[]
}

export interface CustomShoppingItem {
  id: number
  name: string
  checked: boolean
}

export interface ShoppingList {
  week_start: string
  budget: DecimalString | null
  items: ShoppingItem[]
  custom_items: CustomShoppingItem[]
  estimated_total: DecimalString
  package_total: DecimalString
  purchased_total: DecimalString
  remaining_total: DecimalString
  weekly_total: DecimalString
  unpriced_items: number
  over_budget: boolean
}

export interface ModelStatus {
  model: string
  status: 'ready' | 'missing' | 'offline'
}

export interface SuggestionEstimate {
  estimated_total: DecimalString
  budget: DecimalString | null
  unpriced_items: number
}

export interface MenuSuggestion extends SuggestionEstimate {
  mode: 'rules' | 'ollama'
  model: string | null
  entries: (EntryInput & { title: string })[]
}
