import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function login(page: Page, username: string, password: string) {
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  const reply = page.waitForResponse(response => response.url().endsWith('/api/auth/login/') && response.request().method() === 'POST')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  expect((await reply).status()).toBe(200)
  await expect(page.getByRole('heading', { name: 'Centre details' })).toBeVisible()
}

test('manages centre staff, exercises a keyboard dialog, and enforces accountant navigation', async ({ page }) => {
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set a synthetic Playwright account password.')
  const initial = password + '!Synthetic1'
  const replacement = password + '!Synthetic2'
  await page.goto('/')
  await login(page, 'e2e_admin', password)
  await page.getByRole('link', { name: 'Settings', exact: true }).click()
  await page.getByLabel('Centre address').fill('Synthetic Centre Road')
  await page.getByRole('button', { name: 'Save centre settings' }).click()
  await expect(page.getByText('Centre settings saved.')).toBeVisible()
  await page.getByLabel('Staff username').fill('e2e_local_accountant')
  await page.getByLabel('Initial password').fill(initial)
  await page.getByLabel('Staff role').selectOption('accountant')
  await page.getByRole('button', { name: 'Create staff account' }).click()
  await expect(page.getByText('Staff account created.')).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()

  await login(page, 'e2e_local_accountant', initial)
  await expect(page.getByRole('link', { name: 'Settings', exact: true })).toHaveCount(0)
  await expect(page.getByRole('link', { name: 'Attendance', exact: true })).toHaveCount(0)
  await page.getByRole('link', { name: 'Dashboard', exact: true }).click()
  await expect(page.getByText('Monthly collected fees', { exact: true })).toBeVisible()
  for (const width of [360, 390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  await page.setViewportSize({ width: 360, height: 840 })
  const menu = page.getByRole('button', { name: 'Menu', exact: true })
  await menu.focus()
  await page.keyboard.press('Enter')
  await page.getByRole('button', { name: /^(Dark|Light) mode$/ }).click()
  await page.getByRole('button', { name: 'Change password' }).click()
  const dialog = page.getByRole('dialog', { name: 'Change password' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByLabel('Current password')).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog).toHaveCount(0)
  await page.getByRole('button', { name: 'Change password' }).click()
  await dialog.getByLabel('Current password').fill(initial)
  await dialog.getByLabel('New password', { exact: true }).fill(replacement)
  await dialog.getByLabel('Confirm new password').fill(replacement)
  await dialog.getByRole('button', { name: 'Save password' }).click()
  await expect(page.getByText('Password changed. Sign in again.')).toBeVisible()
  await login(page, 'e2e_local_accountant', replacement)
})
