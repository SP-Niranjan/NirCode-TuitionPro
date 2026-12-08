import { expect, test } from '@playwright/test'

test('marks attendance, corrects a record and exports a monthly report', async ({ page }) => {
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set a synthetic Playwright account password.')
  await page.goto('/')
  await page.getByLabel('Username').fill('e2e_admin')
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('heading', { name: "Today's attendance" }).waitFor()
  await page.getByLabel('Active centre').selectOption({ label: 'West Centre' })
  await page.getByRole('link', { name: 'Attendance', exact: true }).click()
  await page.getByLabel('Attendance batch').selectOption({ label: 'Synthetic Billing Batch' })
  await page.getByLabel('Attendance date').fill('2024-01-08')
  await page.getByLabel('Status for Synthetic Billing Learner').selectOption('late')
  await page.getByRole('button', { name: 'Save student' }).click()
  await expect(page.getByText('Attendance saved.')).toBeVisible()
  await page.getByRole('button', { name: 'Correct', exact: true }).click()
  await page.getByLabel('Corrected status').selectOption('present')
  await page.getByLabel('Correction reason').fill('Synthetic register update')
  await page.getByRole('button', { name: 'Save correction' }).click()
  await expect(page.getByText('Attendance corrected.')).toBeVisible()
  await page.getByRole('button', { name: 'Reports', exact: true }).click()
  await page.getByLabel('Group results by').selectOption('month')
  await page.getByRole('button', { name: 'Apply report filters' }).click()
  await expect(page.getByText('2024-01', { exact: true })).toBeVisible()
  const download = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Export Excel' }).click()
  expect((await download).suggestedFilename()).toBe('attendance.xlsx')
  for (const width of [390, 768, 1366]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
})
