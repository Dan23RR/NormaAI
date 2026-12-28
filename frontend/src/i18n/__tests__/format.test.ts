import { describe, expect, it } from 'vitest'
import { parseNumber } from '../format'

describe('parseNumber', () => {
  it.each([
    ['1.200', 1200],
    ['450.000.000', 450_000_000],
    ['€ 4.993.000.000', 4_993_000_000],
    ['1,5', 1.5],
    ['12.5', 12.5],
    ['1200', 1200],
  ] as const)('reads %s in Italian', (raw, value) => {
    expect(parseNumber(raw, 'it-IT')).toBe(value)
  })
  it.each([
    ['4,993,000,000', 4_993_000_000],
    ['1.5', 1.5],
  ] as const)('reads %s in English', (raw, value) => {
    expect(parseNumber(raw, 'en-GB')).toBe(value)
  })
  // Pasted from a balance sheet: read as 4,993 euros, they put a company that is in scope out of it.
  it.each(['4.993 milioni', '€ 4.993 mln', '5 miliardi', '620,5 milioni', '-5', '1200 circa', '', '€'])(
    'does not take "%s" for a number',
    (raw) => {
      expect(parseNumber(raw, 'it-IT')).toBeNull()
      expect(parseNumber(raw, 'en-GB')).toBeNull()
    },
  )
})
