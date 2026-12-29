/**
 * Dates and numbers for the libraries that build text outside React
 * (scope rules, obligations calendar, clipboard). Components format with
 * `useFormatter` from next-intl; both go through the same Intl data, so
 * the output is identical: "2 agosto 2026" / "2 August 2026", "1.200" / "1,200".
 */
import type { DateTimeFormatOptions, NumberFormatOptions } from 'next-intl'
import type { Locale } from './config'
import type { TextContext } from './types'

export type DatePrecision = 'day' | 'month' | 'quarter'

// Typed with next-intl's option types (a subset of Intl's), so the same
// constants serve `useFormatter` in components and `Intl` here.
export const LONG_DATE: DateTimeFormatOptions = { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }
export const MONTH_YEAR: DateTimeFormatOptions = { month: 'long', year: 'numeric', timeZone: 'UTC' }
export const INT: NumberFormatOptions = { maximumFractionDigits: 0, useGrouping: 'always' }
export const EUR: NumberFormatOptions = { style: 'currency', currency: 'EUR', maximumFractionDigits: 0, useGrouping: 'always' }

/** "YYYY-MM-DD" (or a timestamp starting with it) as a UTC date, so the day never shifts with the time zone. */
export function isoToUtcDate(iso: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso.trim())
  if (!m) return null
  const date = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])))
  return Number.isNaN(date.getTime()) ? null : date
}

export function quarterOf(date: Date): number {
  return Math.floor(date.getUTCMonth() / 3) + 1
}

/** "2 agosto 2026", "luglio 2029" or "primo trimestre 2027" depending on precision. */
export function formatDate(iso: string, ctx: TextContext, precision: DatePrecision = 'day'): string {
  const date = isoToUtcDate(iso)
  if (!date) return iso
  if (precision === 'day') return new Intl.DateTimeFormat(ctx.locale, LONG_DATE).format(date)
  if (precision === 'month') return new Intl.DateTimeFormat(ctx.locale, MONTH_YEAR).format(date)
  // Strings on purpose: a number argument would be grouped ("2,027").
  return ctx.t('ui.dates.quarter', { quarter: String(quarterOf(date)), year: String(date.getUTCFullYear()) })
}

/** "Dicembre 2026" / "December 2026": the heading of a month group. */
export function formatMonthHeading(iso: string, locale: Locale): string {
  const date = isoToUtcDate(iso)
  if (!date) return iso
  const text = new Intl.DateTimeFormat(locale, MONTH_YEAR).format(date)
  return text.charAt(0).toUpperCase() + text.slice(1)
}

/**
 * The corpus date as the answer shows it. A value that is not a date comes
 * back as it is: the page never invents a date, but does not hide what the
 * backend sent either.
 */
export function formatCorpusDate(value: string | null | undefined, locale: Locale): string | undefined {
  if (typeof value !== 'string') return undefined
  const trimmed = value.trim()
  if (!trimmed) return undefined
  const date = isoToUtcDate(trimmed)
  if (!date) return trimmed
  try {
    return new Intl.DateTimeFormat(locale, LONG_DATE).format(date)
  } catch {
    return trimmed
  }
}

/** "1.200" / "1,200": thousands grouped also on four digits (Italian CLDR data would write "1200"). */
export function formatInt(n: number, locale: Locale): string {
  return new Intl.NumberFormat(locale, INT).format(n)
}

/** "450.000.000 €" / "€450,000,000" */
export function formatEur(n: number, locale: Locale): string {
  return new Intl.NumberFormat(locale, EUR).format(n)
}

/**
 * "450 milioni di euro", "1,5 miliardi di euro" / "450 million euro", "1.5 billion euro". An amount that one decimal
 * would round is written in full: 450.010.000 euro is above 450 million, 4.993 euro is not "0 million".
 */
export function formatMillionsEur(n: number, ctx: TextContext): string {
  const [unit, key] = n >= 1_000_000_000 ? [1_000_000_000, 'ui.amounts.billionsEur'] : [1_000_000, 'ui.amounts.millionsEur']
  if (n < unit || n % (unit / 10) !== 0) return ctx.t('ui.amounts.eur', { value: formatInt(n, ctx.locale) })
  return ctx.t(key, { value: n / unit })
}

/**
 * A number typed in the conventions of the locale: "1.200", "450.000.000"
 * and "1,5" in Italian; "1,200", "450,000,000" and "1.5" in English. Plain
 * digits, spaces and euro signs are accepted in both, and so is the notation
 * of the other language when it can only be read one way ("4.993.000.000"
 * typed in English). What can be read in two ways is not a number: "2.000" in
 * English is not two employees, and "4.993 milioni" is not four thousand euros.
 */
export function parseNumber(raw: string | number | null | undefined, locale: Locale): number | null {
  if (raw == null) return null
  if (typeof raw === 'number') return Number.isFinite(raw) ? raw : null
  // A separator at the end is a number being typed: "1," on the way to "1,200".
  const s = String(raw).trim().replace(/[\s€]/g, '').replace(/[.,]$/, '')
  if (!/^\d[\d.,]*$/.test(s)) return null
  const marks = s.replace(/\d/g, '')
  if (marks === '') return Number(s)
  // Thousands, then decimals: "1.234,5" or "1,234.5".
  if (/^\d{1,3}(\.\d{3})+,\d+$/.test(s)) return Number(s.replace(/\./g, '').replace(',', '.'))
  if (/^\d{1,3}(,\d{3})+\.\d+$/.test(s)) return Number(s.replace(/,/g, ''))
  if (marks.length > 1) {
    return /^\d{1,3}(\.\d{3})+$|^\d{1,3}(,\d{3})+$/.test(s) ? Number(s.replace(/[.,]/g, '')) : null
  }
  if (/^\d+[.,]\d{1,2}$/.test(s)) return Number(s.replace(',', '.'))
  const group = locale.startsWith('en') ? ',' : '.'
  return marks === group && /^\d{1,3}[.,]\d{3}$/.test(s) ? Number(s.replace(group, '')) : null
}
