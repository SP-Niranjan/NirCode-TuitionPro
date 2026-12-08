import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function login(page: Page, username: string) {
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set TUITIONPRO_E2E_PASSWORD for the synthetic test accounts.')
  await page.goto('/')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Centre details' })).toBeVisible()
}

test('administrator switches centres, updates a name and restores a session', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await login(page, 'e2e_admin')
  await page.getByRole('button', { name: 'Edit name' }).click()
  await page.getByLabel('New centre name').fill('East Centre Revised')
  await page.getByRole('button', { name: 'Save name' }).click()
  await expect(page.getByRole('status')).toHaveText('Centre name updated.')
  await page.getByLabel('Active centre').selectOption({ label: 'West Centre' })
  await expect(page.getByText('e2e-west')).toBeVisible()
  await page.reload()
  await expect(page.getByRole('definition').filter({ hasText: 'East Centre Revised' })).toBeVisible()
  for (const width of [768, 390]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  await page.getByRole('button', { name: 'Menu', exact: true }).click()
  await page.getByRole('button', { name: 'Dark mode' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
})

test('teacher sees their own centre with read-only details', async ({ page }) => {
  await login(page, 'e2e_teacher')
  await expect(page.getByLabel('Active centre').locator('option')).toHaveCount(1)
  await expect(page.getByRole('button', { name: 'Edit name' })).toHaveCount(0)
})
