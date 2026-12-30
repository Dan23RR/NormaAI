import { describe, expect, it } from 'vitest'
import { withoutQuery } from '../SiteAnalytics'

describe('visit statistics', () => {
  it.each([
    ['https://normaai.org/codex?lead=abc', 'https://normaai.org/codex'],
    ['https://normaai.org/reset-password?token=secret#x', 'https://normaai.org/reset-password'],
    ['https://normaai.org/#codex', 'https://normaai.org/'],
    ['https://normaai.org/metodo', 'https://normaai.org/metodo'],
  ])('%s is sent as %s', (url, sent) => {
    expect(withoutQuery({ type: 'pageview', url })).toEqual({ type: 'pageview', url: sent })
  })
})
