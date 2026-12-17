import { describe, expect, it } from 'vitest'
import { consolidatedCelex, eurlexUrl } from '../sources'

describe('consolidatedCelex', () => {
  it('names a consolidated text as EUR-Lex does', () => {
    expect(consolidatedCelex('32024R1689', '2026-07-27')).toBe('02024R1689-20260727')
    expect(consolidatedCelex('32022L2464', '2026-03-18')).toBe('02022L2464-20260318')
    expect(consolidatedCelex(' 32024L1760 ', ' 2026-03-18 ')).toBe('02024L1760-20260318')
    expect(eurlexUrl(consolidatedCelex('32013L0034', '2026-03-18') ?? '', 'EN')).toBe(
      'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:02013L0034-20260318',
    )
  })

  it.each([
    ['a proposal', '52021PC0206', '2026-07-27'],
    ['a consolidated text', '02024R1689-20260727', '2026-07-27'],
    ['a CELEX in lower case', '32024r1689', '2026-07-27'],
    ['a date written the Italian way', '32024R1689', '27/07/2026'],
    ['a date with a time', '32024R1689', '2026-07-27T00:00:00Z'],
    ['month 13', '32024R1689', '2026-13-01'],
    ['month 0', '32024R1689', '2026-00-10'],
    ['30 February', '32024R1689', '2026-02-30'],
    ['29 February of a common year', '32024R1689', '2026-02-29'],
    ['31 April', '32024R1689', '2026-04-31'],
    ['day 0', '32024R1689', '2026-07-00'],
    ['no date', '32024R1689', ''],
  ])('gives nothing for %s', (_, celex, date) => {
    expect(consolidatedCelex(celex, date)).toBeUndefined()
  })
})
