import AxeBuilder from '@axe-core/playwright'
import { expect, type Page } from '@playwright/test'
import { screenshot } from './rh020-support'

export const widths = [360, 390, 768, 1024, 1280, 1440]
const tags = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']

export async function checkLayout(page: Page, view: string, selector: string, mobileShot?: string, prefix = 'RH020') {
  for (const width of widths) {
    await page.setViewportSize({ width, height: 900 })
    const region = page.locator(selector)
    await expect(region).toBeVisible()
    const dimensions = () => region.evaluate((surface) => ({
      document: document.documentElement.scrollWidth,
      region: surface.scrollWidth,
      client: surface.clientWidth,
    }))
    await expect.poll(async () => {
      const size = await dimensions()
      return size.document <= width && size.region <= size.client
    }).toBe(true)
    const size = await dimensions()
    console.log(`${prefix}_RESPONSIVE view=${view} width=${width} doc=${size.document} region=${size.region} client=${size.client}`)
    if (width === 360 || width === 1440) {
      const result = await new AxeBuilder({ page }).include(selector).withTags(tags).analyze()
      expect(result.violations.map((violation) => violation.id)).toEqual([])
      expect(result.passes.length).toBeGreaterThan(0)
      const review = result.incomplete.map(({ id }) => id).sort().join(',') || '-'
      console.log(`${prefix}_A11Y view=${view} width=${width} violations=${result.violations.length} passes=${result.passes.length} incomplete=${result.incomplete.length} review=${review}`)
    }
    if (width === 360 && mobileShot) await screenshot(page, mobileShot, prefix.toLowerCase())
  }
}
