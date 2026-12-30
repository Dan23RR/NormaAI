/**
 * The two languages of the interface.
 *
 * The language code ("it" | "en") is what the cookie, the localStorage key
 * and the selectors use, and the name of the messages file. The locale is
 * the BCP 47 tag next-intl formats with: Italian conventions for Italian,
 * British English for English ("2 August 2026", "1,200", "€450,000,000").
 */
export const LANGUAGES = ['it', 'en'] as const
export type Language = (typeof LANGUAGES)[number]

export const LOCALES = { it: 'it-IT', en: 'en-GB' } as const
export type Locale = (typeof LOCALES)[Language]

export const DEFAULT_LANGUAGE: Language = 'it'

/** Cookie read by the server on every request (src/i18n/request.ts): one year, SameSite=Lax. */
export const LOCALE_COOKIE = 'normaai.locale'
export const LOCALE_COOKIE_MAX_AGE = 60 * 60 * 24 * 365
/** Key the previous interface used in localStorage; still written for compatibility. */
export const LOCALE_STORAGE_KEY = 'normaai_locale'

export function isLanguage(value: unknown): value is Language {
  return typeof value === 'string' && (LANGUAGES as readonly string[]).includes(value)
}

/** Any value (cookie, storage, query) as a language; anything unknown is Italian. */
export function toLanguage(value: unknown): Language {
  return isLanguage(value) ? value : DEFAULT_LANGUAGE
}

/**
 * The language of a visitor who has not chosen one: the first of Italian and
 * English in the browser's Accept-Language header, by weight. Any other
 * language reads English. Without a header (most crawlers): Italian.
 */
export function browserLanguage(acceptLanguage: string | null | undefined): Language {
  const wanted = String(acceptLanguage ?? '')
    .split(',')
    .map((part, order) => {
      const [tag, ...params] = part.trim().toLowerCase().split(';')
      const q = params.map((p) => p.trim()).find((p) => p.startsWith('q='))
      const weight = q === undefined ? 1 : Number(q.slice(2))
      return { tag, order, weight: Number.isFinite(weight) ? weight : 0 }
    })
    .filter((l) => l.tag !== '' && l.tag !== '*' && l.weight > 0)
    .sort((a, b) => b.weight - a.weight || a.order - b.order)
  if (wanted.length === 0) return DEFAULT_LANGUAGE
  const known = wanted.map((l) => l.tag.split('-')[0]).find(isLanguage)
  return known ?? 'en'
}

/** The language of a request: the one chosen (cookie), else the browser's. */
export function requestLanguage(cookie: unknown, acceptLanguage: string | null | undefined): Language {
  return isLanguage(cookie) ? cookie : browserLanguage(acceptLanguage)
}

export function localeOf(language: Language): Locale {
  return LOCALES[language]
}

/** "en-GB" -> "en"; anything else -> "it". */
export function languageOf(locale: string): Language {
  return locale.toLowerCase().startsWith('en') ? 'en' : 'it'
}

/** The language of the EUR-Lex text to link to. */
export function eurlexLang(locale: string): 'IT' | 'EN' {
  return languageOf(locale) === 'en' ? 'EN' : 'IT'
}
