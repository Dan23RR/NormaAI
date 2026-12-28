import { describe, expect, it } from 'vitest'
import { browserLanguage, requestLanguage } from '../config'

describe('the language of a visitor who has not chosen one', () => {
  it.each([
    ['it-IT,it;q=0.9,en;q=0.8', 'it'],
    ['en-GB,en;q=0.9', 'en'],
    ['en;q=0.5, it;q=0.9', 'it'],
    ['de-DE,de;q=0.9,en;q=0.8', 'en'],
    ['fr-FR,fr;q=0.9,it;q=0.3', 'it'],
    ['fr-BE', 'en'],
    ['nl, en;q=0', 'en'],
    ['*', 'it'],
    ['', 'it'],
    [null, 'it'],
  ] as const)('%s: %s', (header, language) => {
    expect(browserLanguage(header)).toBe(language)
  })

  it('gives way to the language chosen, and only to a real one', () => {
    expect(requestLanguage('it', 'en-GB')).toBe('it')
    expect(requestLanguage('en', 'it-IT')).toBe('en')
    expect(requestLanguage('xx', 'en-GB')).toBe('en')
    expect(requestLanguage(undefined, null)).toBe('it')
  })
})
