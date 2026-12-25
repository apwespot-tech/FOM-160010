import { randomUUID } from 'node:crypto'
import { expect, test, type Page } from '@playwright/test'

const credentials = () => ({ email: `${randomUUID()}@example.com`, password: randomUUID() })

async function authenticate(page: Page, account: ReturnType<typeof credentials>, register = true) {
  await page.goto('/auth')
  if (register) await page.getByRole('button', { name: 'Регистрация' }).click()
  await page.getByLabel('Электронная почта').fill(account.email)
  await page.getByLabel('Пароль', { exact: true }).fill(account.password)
  await page.getByRole('button', { name: register ? 'Создать аккаунт' : 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Меню недели' })).toBeVisible()
}

async function signOut(page: Page) {
  await page.getByRole('button', { name: 'Выйти из аккаунта' }).click()
  await expect(page.getByRole('button', { name: 'Войти' })).toBeVisible()
}

test('ручные покупки изолированы при смене аккаунта в одном браузере', async ({ page }) => {
  const first = credentials()
  const shopping = page.getByRole('link', { name: 'Список покупок' })
  const purchase = page.getByRole('button', { name: 'Отметить покупку: Чай' })
  const checked = page.getByRole('button', { name: 'Снять отметку: Чай' })
  await authenticate(page, first)
  await shopping.click()
  await page.getByLabel('Своя позиция').fill('Чай')
  await page.getByRole('button', { name: 'Добавить', exact: true }).click()
  await purchase.click()
  await expect(checked).toBeVisible()
  await signOut(page)
  await authenticate(page, credentials())
  await shopping.click()
  await expect(page.getByRole('heading', { name: 'Покупок пока нет' })).toBeVisible()
  await expect(page.getByText('Чай', { exact: true })).toHaveCount(0)
  await signOut(page)
  await authenticate(page, first, false)
  await shopping.click()
  await expect(checked).toBeVisible()
  await page.getByRole('button', { name: 'Удалить Чай' }).click()
  await expect(page.getByRole('heading', { name: 'Покупок пока нет' })).toBeVisible()
})

test('предупреждение видно в недельной сетке и в мобильном меню дня', async ({ page }) => {
  await authenticate(page, credentials())
  await page.getByRole('link', { name: 'Рецепты', exact: true }).click()
  await page.getByRole('heading', { name: 'Овсянка с ягодами' }).click()
  await page.getByRole('button', { name: /Добавить в меню,/ }).click()
  await page.getByRole('dialog').getByRole('button', { name: /^Добавить,/ }).click()
  await page.getByRole('link', { name: 'Открыть меню' }).click()
  await page.getByRole('button', { name: 'Задать лимит' }).click()
  await page.getByRole('checkbox', { name: 'Молоко' }).check()
  await page.getByRole('button', { name: 'Сохранить настройки' }).click()
  await expect(page.getByRole('region', { name: 'Недельная сетка меню' }).getByText('Исключённый продукт')).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByRole('region', { name: /^Меню на / }).getByText('Исключённый продукт')).toBeVisible()
})

test('при сбое Ollama помощник предлагает явный переход к правилам', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await authenticate(page, credentials())
  let ready = false
  await page.route('**/api/agent/status', route => route.fulfill({
    json: { model: 'qwen3:4b', status: ready ? 'ready' : 'missing' },
  }))
  await page.getByRole('button', { name: 'Подобрать блюдо', exact: true }).click()
  const dialog = page.getByRole('dialog')
  const run = dialog.getByRole('button', { name: 'Подобрать блюда', exact: true })
  const rules = dialog.getByRole('button', { name: 'По правилам' })
  const save = dialog.getByRole('button', { name: 'Добавить в меню' })
  await expect(rules).toHaveAttribute('aria-pressed', 'true')
  await dialog.getByRole('button', { name: /Ollama/ }).click()
  await expect(run).toBeDisabled()
  ready = true
  await dialog.getByRole('button', { name: 'Проверить ещё раз' }).click()
  await dialog.getByLabel('Пожелания к меню').fill('Без рыбы')
  await page.route('**/api/agent', route => {
    const state = route.request().postDataJSON().state
    expect(state.mode).toBe('ollama')
    expect(state.prompt).toBe('Без рыбы')
    return route.fulfill({ status: 504, json: { detail: 'Ollama не успела ответить.' } })
  }, { times: 1 })
  await run.click()
  await expect(dialog.getByRole('alert')).toContainText('Ollama не успела ответить')
  await expect(save).toHaveCount(0)
  await rules.click()
  await run.click()
  await expect(dialog.getByRole('status')).toContainText('Меню для свободных дней готово')
  await expect(dialog.getByRole('listitem')).toHaveCount(7)
  await save.click()
  await expect(dialog).toHaveCount(0)
  await page.reload()
  await expect(page.getByRole('region', { name: /^Меню на / })).toBeVisible()
})

if (process.env.TEST_OLLAMA === '1') {
  test('локальная Ollama выбирает блюда по пожеланиям, подтверждение сохраняет неделю', async ({ page }) => {
    test.setTimeout(150_000)
    await authenticate(page, credentials())
    await page.getByRole('button', { name: 'Подобрать блюдо', exact: true }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog.getByText(/^Модель /)).toBeVisible()
    const prompt = dialog.getByLabel('Пожелания к меню')
    await prompt.fill('Только паста с шампиньонами на каждый ужин до 3 000 ₽')
    await dialog.getByRole('button', { name: 'Подобрать блюда', exact: true }).click()
    const save = dialog.getByRole('button', { name: 'Добавить в меню' })
    await expect(save).toBeVisible({ timeout: 125_000 })
    await expect(dialog.getByRole('status')).toContainText(/Подбор .*Лимит на неделю — 3\s*000,00/)
    await expect(dialog.getByRole('listitem')).toHaveCount(7)
    await expect(dialog.getByText('Паста с шампиньонами', { exact: true })).toHaveCount(7)
    await save.click()
    await expect(dialog).toHaveCount(0)
    await page.reload()
    const grid = page.getByRole('region', { name: 'Недельная сетка меню' })
    await expect(grid.getByText('Паста с шампиньонами', { exact: true })).toHaveCount(7)
  })
}
