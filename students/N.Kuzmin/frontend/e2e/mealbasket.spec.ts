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
