import { expect, test } from '@playwright/test'

test('previews a fee reminder and only opens the mocked WhatsApp link after review', async ({ page }) => {
  await page.addInitScript(() => {
    window.open = () => ({
      opener: null,
      close() {},
      location: { replace(url: string) { document.documentElement.dataset.mockWhatsApp = url } },
    } as unknown as Window)
  })
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set a synthetic Playwright account password.')
  await page.goto('/')
  await page.getByLabel('Username').fill('e2e_admin')
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Active centre').selectOption({ label: 'West Centre' })
  await page.getByRole('link', { name: 'Fees and payments' }).click()
  await page.getByRole('button', { name: 'Monthly billing' }).click()
  await page.getByLabel('Billing month', { exact: true }).fill('2024-01')
  await page.getByRole('button', { name: 'Generate bills' }).click()
  await expect(page.getByText('Monthly billing run completed.')).toBeVisible()
  await page.getByRole('link', { name: 'Notifications', exact: true }).click()
  await page.getByLabel('Reminder type').selectOption('pending')
  await page.getByLabel('Message template').selectOption({ label: 'Tamil fee reminder' })
  await page.getByRole('button', { name: 'Prepare and review' }).click()
  const preview = page.getByRole('region', { name: 'Notification review' })
  await expect(preview.getByText(/வணக்கம்.*₹500.00/)).toBeVisible()
  await expect(preview.getByText(/\+12025550123/)).toBeVisible()
  const open = preview.getByRole('button', { name: 'Open WhatsApp' })
  await expect(open).toBeDisabled()
  await preview.getByRole('checkbox', { name: /I reviewed the recipient/ }).check()
  await open.click()
  await expect(preview.getByRole('status')).toHaveText('WhatsApp opened')
  const handoff = await page.locator('html').getAttribute('data-mock-whats-app')
  expect(new URL(handoff!).host).toBe('wa.me')
  expect(new URL(handoff!).searchParams.get('text')).toContain('₹500.00')
  page.once('dialog', dialog => dialog.accept())
  await preview.getByRole('button', { name: 'Report manually sent' }).click()
  await expect(preview.getByRole('status')).toHaveText('Manually reported sent')
  await page.getByRole('button', { name: 'History', exact: true }).click()
  await expect(page.getByText(/Manually reported sent · Opened by/)).toBeVisible()
  for (const width of [390, 768, 1366]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
})
