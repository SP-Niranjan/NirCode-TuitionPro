import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function openStudents(page: Page, username: string) {
  const password = process.env.TUITIONPRO_E2E_PASSWORD
  if (!password) throw new Error('Set a synthetic Playwright account password.')
  await page.goto('/')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('heading', { name: 'Centre details' }).waitFor()
  await page.getByRole('link', { name: 'Students', exact: true }).click()
}

test('admin admits, edits, exports and archives a student across screen sizes', async ({ page }) => {
  await openStudents(page, 'e2e_admin')
  await page.getByRole('button', { name: 'Academic setup' }).click()
  await page.getByRole('button', { name: 'Add batch' }).click()
  await page.getByLabel('Name', { exact: true }).fill('Synthetic Evening')
  await page.getByLabel('Start time').fill('16:00')
  await page.getByLabel('End time').fill('17:00')
  await page.getByLabel('Tuesday').check()
  await page.getByLabel('Assigned teacher').selectOption({ label: 'e2e_teacher' })
  await page.getByRole('button', { name: 'Save batch' }).click()
  await expect(page.getByText('Academic item created.')).toBeVisible()

  await page.getByRole('button', { name: 'Admit student' }).click()
  await page.getByLabel('Full name').fill('Synthetic E2E Learner')
  await page.getByLabel('Date of birth').fill('2017-01-01')
  await page.getByLabel('Gender').fill('Not specified')
  await page.getByLabel('School name').fill('Synthetic School')
  await page.getByLabel('Admission date').fill('2024-06-01')
  await page.getByLabel('Standard', { exact: true }).selectOption('4')
  await page.getByLabel('Educational board').selectOption({ label: 'CBSE' })
  await page.getByLabel('Medium', { exact: true }).selectOption({ label: 'Tamil' })
  await page.getByLabel('Batch', { exact: true }).selectOption({ label: 'Synthetic Evening' })
  await page.getByLabel('Residential address').fill('Synthetic Road')
  await page.getByLabel('Guardian name').fill('Synthetic Guardian')
  await page.getByLabel('Relationship').fill('Parent')
  await page.getByLabel('Phone number').fill('5550001234')
  await page.getByRole('button', { name: 'Save student' }).click()
  await expect(page.getByText('Student admitted.')).toBeVisible()
  await expect(page.getByText(/STU-[A-F0-9]{16}/)).toBeVisible()

  await page.getByLabel('Photo file', { exact: true }).setInputFiles({
    name: 'synthetic.png',
    mimeType: 'image/png',
    buffer: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAQAAAAECAIAAAAmkwkpAAAAE0lEQVR4nGNkYGhggAEmOAsvBwAZhACIfojS8QAAAABJRU5ErkJggg==', 'base64'),
  })
  await page.getByRole('button', { name: 'Upload photo' }).click()
  await expect(page.getByRole('img', { name: 'Photograph of Synthetic E2E Learner' })).toBeVisible()

  await page.getByRole('button', { name: 'Edit profile' }).click()
  await page.getByLabel('School name').fill('Updated Synthetic School')
  await page.getByRole('button', { name: 'Save student' }).click()
  await expect(page.getByText('Updated Synthetic School')).toBeVisible()
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 840 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }

  await page.getByRole('button', { name: 'Student directory' }).click()
  await page.getByLabel('Search students').fill('5550001234')
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.getByRole('button', { name: /Synthetic E2E Learner/ })).toBeVisible()
  for (const [button, extension] of [['Export CSV', 'csv'], ['Export Excel', 'xlsx']]) {
    const download = page.waitForEvent('download')
    await page.getByRole('button', { name: button }).click()
    expect((await download).suggestedFilename()).toBe('students.' + extension)
  }

  await page.getByRole('button', { name: /Synthetic E2E Learner/ }).click()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Archive student' }).click()
  await expect(page.getByText('Student archived.')).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Remove photo' }).click()
  await expect(page.getByText('Photo removed.')).toBeVisible()
  await page.getByRole('button', { name: 'Student directory' }).click()
  await expect(page.getByText('No students match these filters.')).toBeVisible()
  await page.getByLabel('Archived only').check()
  await page.getByRole('button', { name: 'Apply filters' }).click()
  await expect(page.getByRole('button', { name: /Synthetic E2E Learner/ })).toBeVisible()
})

test('teacher has a read-only student directory', async ({ page }) => {
  await openStudents(page, 'e2e_teacher')
  await expect(page.getByRole('heading', { name: 'Student directory' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Admit student' })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Export CSV' })).toHaveCount(0)
})
