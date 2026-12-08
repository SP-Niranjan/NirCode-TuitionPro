import { expect, test } from '@playwright/test'

test('renders the dashboard and exports the filtered report at supported widths', async ({ page }) => {
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set a synthetic Playwright account password.')
  await page.goto('/')
  await page.getByLabel('Username').fill('e2e_admin')
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Active centre').selectOption({ label: 'West Centre' })
  await page.getByRole('link', { name: 'Dashboard', exact: true }).click()
  await expect(page.getByRole('img', { name: 'Students by standard' })).toBeVisible()
  await page.getByLabel('Filter month').fill('2024-01')
  await page.getByRole('button', { name: 'Apply dashboard filters' }).click()
  await expect(page.getByText('Monthly collected fees', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'View reports' }).click()
  await page.getByLabel('Report type').selectOption('register')
  await page.getByLabel('Search reports').fill('Synthetic Billing Learner')
  await page.getByRole('button', { name: 'Apply report filters' }).click()
  await expect(page.getByRole('cell', { name: 'Synthetic Billing Learner' })).toBeVisible()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export CSV' }).click()
  expect((await downloaded).suggestedFilename()).toBe('register.csv')
  for (const width of [390, 768, 1366]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
})
