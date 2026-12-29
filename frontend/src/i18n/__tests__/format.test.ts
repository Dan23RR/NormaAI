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
    ['1.234,5', 1234.5],
    ['1,234.5', 1234.5],
    ['4,993,000,000', 4_993_000_000],
    ['1.', 1],
  ] as const)('reads %s in Italian', (raw, value) => {
    expect(parseNumber(raw, 'it-IT')).toBe(value)
  })
  it.each([
    ['4,993,000,000', 4_993_000_000],
    ['1.5', 1.5],
    ['12,5', 12.5],
    ['1,200', 1200],
    ['1,234.5', 1234.5],
    ['1.234,5', 1234.5],
    ['4.993.000.000', 4_993_000_000],
    ['1,', 1],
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
  // The decimal mark of the language with three digits after it: 2 or 2,000? A guess made "2.000" two employees.
  it('does not guess between two readings', () => {
    expect(parseNumber('2.000', 'en-GB')).toBeNull()
    expect(parseNumber('4.993', 'en-GB')).toBeNull()
    expect(parseNumber('2,000', 'it-IT')).toBeNull()
    expect(parseNumber('4993.000', 'it-IT')).toBeNull()
  })
  it.each(['4.99.3', '1,2,3', '4.993,000.5', '1..2', '1.234567'])('does not read "%s"', (raw) => {
    expect(parseNumber(raw, 'it-IT')).toBeNull()
    expect(parseNumber(raw, 'en-GB')).toBeNull()
  })
})
