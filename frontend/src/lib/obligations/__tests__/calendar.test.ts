import { describe, it, expect } from 'vitest'
import { CALENDAR_SOURCE_IDS, OBLIGATION_DATA, obligations, upcoming, past, groupByMonth, isPast, verifiedOnly } from '../calendar'
import { parseIsoDate, toIsoDate } from '../dates'
import { formatDate, formatMonthHeading } from '@/i18n/format'
import { hasLegalSource, verificationOf, verifiedOn } from '@/lib/verification'
import { textContextFor } from '@/test/i18n'

const TODAY = new Date(2026, 10, 11) // 11 novembre 2026
const it_ = textContextFor('it')
const en = textContextFor('en')
const LIST = obligations(it_)

describe('obligations', () => {
  it('every entry is dated to the day and written out in both languages', () => {
    expect(OBLIGATION_DATA.length).toBeGreaterThanOrEqual(20)
    for (const o of LIST) {
      expect(o.date).toMatch(/^\d{4}-\d{2}-\d{2}$/)
      expect(o.precision).toBe('day')
      expect(o.title.length).toBeGreaterThan(0)
      expect(o.who.length).toBeGreaterThan(0)
      expect(o.what.length).toBeGreaterThan(0)
    }
    for (const o of obligations(en)) {
      expect(o.title.length).toBeGreaterThan(0)
      expect(o.who.length).toBeGreaterThan(0)
      expect(o.what.length).toBeGreaterThan(0)
    }
  })

  it('has unique ids', () => {
    const ids = OBLIGATION_DATA.map((o) => o.id)
    expect(new Set(ids).size).toBe(ids.length)
  })

  it('gives every entry its own registry source and the date that source was verified on', () => {
    for (const data of OBLIGATION_DATA) {
      expect(hasLegalSource(data.source), data.id).toBe(true)
      for (const id of data.related) expect(hasLegalSource(id), `${data.id} ${id}`).toBe(true)
    }
    for (const o of LIST) {
      expect(o.source.status, o.id).toBe('verified')
      expect(o.verifiedOn, o.id).toBe(verifiedOn(o.source.id))
      expect(o.verifiedOn, o.id).toMatch(/^\d{4}-\d{2}-\d{2}$/)
      expect(o.source.quote, o.id).toBeTruthy()
      expect(o.source.url, o.id).toMatch(/^https:\/\//)
      for (const s of o.related) expect(s.status, `${o.id} ${s.id}`).toBe('verified')
    }
    expect(verifiedOnly(LIST)).toHaveLength(LIST.length)
    expect(CALENDAR_SOURCE_IDS.length).toBeGreaterThan(OBLIGATION_DATA.length)
  })

  it('holds the dates the official texts state', () => {
    const byId = Object.fromEntries(OBLIGATION_DATA.map((o) => [o.id, o.date]))
    expect(byId['aiact-art50']).toBe('2026-08-02')
    expect(byId['cra-reporting']).toBe('2026-09-11')
    expect(byId['ai-work-decree']).toBe('2026-10-23')
    expect(byId['aiact-legacy-marking']).toBe('2026-12-02')
    expect(byId['aiact-new-prohibitions']).toBe('2026-12-02')
    expect(byId['eudr-application']).toBe('2026-12-30')
    expect(byId['nis2-csirt-contact-2026']).toBe('2026-12-31')
    expect(byId['csrd-first-year']).toBe('2027-01-01')
    expect(byId['nis2-incidents-2026']).toBe('2027-01-01')
    expect(byId['machinery-application']).toBe('2027-01-20')
    expect(byId['nis2-registration']).toBe('2027-02-28')
    expect(byId['omnibus-transposition']).toBe('2027-03-19')
    expect(byId['nis2-annual-update']).toBe('2027-05-31')
    expect(byId['pay-gap-first-data']).toBe('2027-06-07')
    expect(byId['eudr-small-operators']).toBe('2027-06-30')
    expect(byId['nis2-activities-list']).toBe('2027-06-30')
    expect(byId['csddd-guidelines']).toBe('2027-07-26')
    expect(byId['nis2-measures-2026']).toBe('2027-07-31')
    expect(byId['aiact-high-risk-annex-iii']).toBe('2027-12-02')
    expect(byId['cra-full-application']).toBe('2027-12-11')
    expect(byId['csddd-transposition']).toBe('2028-07-26')
    expect(byId['aiact-high-risk-annex-i']).toBe('2028-08-02')
    expect(byId['csddd-first-compliance']).toBe('2029-07-26')
    expect(byId['aiact-public-authorities-legacy']).toBe('2030-08-02')
    expect(byId['aiact-large-scale-it-legacy']).toBe('2030-12-31')
  })

  it('says next to the high-risk dates what Art. 111 provides for the systems already on the market', () => {
    // The condition, the exception and the cases left out: dropping one changes what the reader does.
    const said = {
      it: {
        cutoff: 'prima della data di applicazione del capo III (l’art. 113 ne indica più d’una)',
        changes: 'solo se da quella data la progettazione subisce modifiche significative',
        until: 'Prima il regolamento si applica solo se, dalla data di applicazione del capo III, la progettazione subisce modifiche significative',
        prohibitions: 'i divieti dell’art. 5 valgono comunque',
        firstUnit: 'Conta quando è stata immessa sul mercato o messa in servizio la prima unità di quel tipo e modello nell’Unione, non quando si compra la propria (considerando 39 del regolamento (UE) 2026/1744)',
        annexX: 'componenti dei sistemi IT su larga scala dell’allegato X immessi sul mercato o messi in servizio prima del 2 agosto 2027 il termine è il 31 dicembre 2030',
        others: 'diversi dai sistemi dell’art. 111, par. 1, che hanno tempo fino al 31 dicembre 2030',
      },
      en: {
        cutoff: 'before the date of application of Chapter III (Art. 113 gives more than one)',
        changes: 'only if, as from that date, the design undergoes significant changes',
        until: 'Until then the Regulation applies only if, as from the date of application of Chapter III, the design undergoes significant changes',
        prohibitions: 'the prohibitions of Art. 5 apply regardless',
        firstUnit: 'What counts is when the first unit of that type and model was placed on the market or put into service in the Union, not when you buy yours (recital 39 of Regulation (EU) 2026/1744)',
        annexX: 'components of the large-scale IT systems of Annex X placed on the market or put into service before 2 August 2027 the deadline is 31 December 2030',
        others: 'other than the systems of Art. 111(1), which have until 31 December 2030',
      },
    }
    for (const [language, ctx] of [['it', it_], ['en', en]] as const) {
      const words = said[language]
      const byId = Object.fromEntries(obligations(ctx).map((o) => [o.id, o]))
      const authorities = byId['aiact-public-authorities-legacy']
      expect(authorities.who).toContain(words.cutoff)
      expect(authorities.who).toContain(words.others)
      expect(authorities.what).toContain(words.until)
      expect(authorities.what).toContain(words.prohibitions)
      const components = byId['aiact-large-scale-it-legacy']
      expect(components.who).toContain(formatDate('2027-08-02', ctx))
      expect(components.what).toContain(words.prohibitions)
      for (const id of ['aiact-high-risk-annex-iii', 'aiact-high-risk-annex-i']) {
        for (const part of [words.cutoff, words.changes, words.prohibitions, words.firstUnit, words.annexX]) {
          expect(byId[id].legacy, id).toContain(part)
        }
        expect(byId[id].legacy, id).toContain(formatDate(authorities.date, ctx))
        expect(byId[id].related.map((s) => s.id), id).toEqual(
          expect.arrayContaining(['ai-act-111-1', 'ai-act-111-2', 'ai-act-113-b', 'reg-2026-1744-recital-39']),
        )
      }
    }
    // The date of the first unit of the type and model, not of each unit: the recital the note quotes.
    expect(verificationOf('reg-2026-1744-recital-39')?.official_quote).toMatch(/articolo 111, paragrafo 2, .* la prima unità di quel tipo e modello/)
    // Article 111(1) covers the components placed before that day, not every component of Annex X.
    expect(verificationOf('ai-act-111-1')?.official_quote).toContain('prima del 2 agosto 2027')
    // "More than one" is a fact of the text: two passages the entries cite give Chapter III different dates.
    expect(verificationOf('ai-act-113-b')?.official_quote).toMatch(/^Il capo III, sezione 4, .*2 agosto 2025/)
    expect(verificationOf('ai-act-113-c-i')?.official_quote).toMatch(/^Il capo III, sezioni 1, 2 e 3, [^]*2 dicembre 2027/)
  })

  it('speaks the language of the interface with the official act names', () => {
    const entry = obligations(en).find((o) => o.id === 'aiact-art50')
    expect(entry?.title).toBe('AI Act: transparency obligations of Art. 50')
    expect(entry?.source.act).toBe('Regulation (EU) 2024/1689 (AI Act)')
    expect(entry?.source.article).toBe('Art. 113, second paragraph')
    expect(entry?.source.url).toContain('/legal-content/EN/')
    const italian = LIST.find((o) => o.id === 'aiact-art50')
    expect(italian?.source.act).toBe('Regolamento (UE) 2024/1689 (AI Act)')
    expect(italian?.source.quote).toBe('Si applica a decorrere dal 2 agosto 2026')
  })

  it('shows nothing internal: no guide, no file path, no pending note, in either language', () => {
    for (const ctx of [it_, en]) {
      for (const o of obligations(ctx)) {
        const text = `${o.title} ${o.who} ${o.what} ${o.legacy ?? ''}`
        expect(text, o.id).not.toMatch(/\bCodex\b|\bADR-?\d|\bprompts?\b|\.planning|riga \d|\.txt|\.tsx?\b|da confermare|to be confirmed|non confermat|not confirmed/i)
      }
    }
  })
})

describe('upcoming', () => {
  it('returns the verified entries of the next twelve months, ascending', () => {
    const list = upcoming(TODAY, 365, LIST)
    expect(list.map((o) => o.id)).toEqual([
      'aiact-legacy-marking',
      'aiact-new-prohibitions',
      'eudr-application',
      'nis2-csirt-contact-2026',
      'csrd-first-year',
      'nis2-incidents-2026',
      'machinery-application',
      'nis2-registration',
      'omnibus-transposition',
      'nis2-annual-update',
      'pay-gap-first-data',
      'eudr-small-operators',
      'nis2-activities-list',
      'csddd-guidelines',
      'nis2-measures-2026',
      'aiact-gpai-legacy',
    ])
    const dates = list.map((o) => o.date)
    expect([...dates].sort()).toEqual(dates)
  })
  it('is inclusive at both ends of the window', () => {
    expect(upcoming(new Date(2026, 11, 2), 0, LIST).map((o) => o.id)).toEqual(['aiact-legacy-marking', 'aiact-new-prohibitions'])
    expect(upcoming(new Date(2026, 11, 29), 1, LIST).map((o) => o.id)).toEqual(['eudr-application'])
    expect(upcoming(new Date(2026, 11, 3), 10, LIST)).toHaveLength(0)
  })
  it('does not include the day before the window starts', () => {
    const list = upcoming(new Date(2026, 9, 24), 365, LIST)
    expect(list.map((o) => o.id)).not.toContain('ai-work-decree')
  })
})

describe('past', () => {
  it('returns entries before today, most recent first', () => {
    const list = past(TODAY, LIST)
    expect(list.map((o) => o.id)).toEqual([
      'ai-work-decree',
      'cra-reporting',
      'aiact-art50',
      'aiact-gpai',
      'aiact-art4-art5',
      'dora-application',
      'nis2-application',
    ])
    expect(list.every((o) => isPast(o, TODAY))).toBe(true)
  })
})

describe('groupByMonth', () => {
  it('groups the next twelve months by month in order', () => {
    const groups = groupByMonth(upcoming(TODAY, 365, LIST))
    expect(groups.map((g) => g.key)).toEqual(['2026-12', '2027-01', '2027-02', '2027-03', '2027-05', '2027-06', '2027-07', '2027-08'])
    expect(groups[0].items.map((o) => o.id)).toEqual([
      'aiact-legacy-marking',
      'aiact-new-prohibitions',
      'eudr-application',
      'nis2-csirt-contact-2026',
    ])
    expect(formatMonthHeading(groups[0].firstDay, 'it-IT')).toBe('Dicembre 2026')
    expect(formatMonthHeading(groups[0].firstDay, 'en-GB')).toBe('December 2026')
  })
})

describe('dates', () => {
  it('formats long dates and precisions per language', () => {
    expect(formatDate('2026-08-02', it_)).toBe('2 agosto 2026')
    expect(formatDate('2029-07-01', it_, 'month')).toBe('luglio 2029')
    expect(formatDate('2027-01-01', it_, 'quarter')).toBe('primo trimestre 2027')
    expect(formatDate('2028-04-01', it_, 'quarter')).toBe('secondo trimestre 2028')
    expect(formatDate('2026-08-02', en)).toBe('2 August 2026')
    expect(formatDate('2029-07-01', en, 'month')).toBe('July 2029')
    expect(formatDate('2027-01-01', en, 'quarter')).toBe('Q1 2027')
  })
  it('parses and serialises without a time-zone shift', () => {
    expect(toIsoDate(parseIsoDate('2026-12-02'))).toBe('2026-12-02')
  })
})
