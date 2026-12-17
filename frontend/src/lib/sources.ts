/**
 * A source as the interface shows it: the act, the article, the exact
 * passage and whether that passage was found in the official text.
 */
export type SourceStatus = 'verified' | 'unverified' | 'pending'

export interface Source {
  id: string
  /** 1-based number used as the in-text marker, e.g. [1]. */
  index: number
  /** Act title as cited: "Regolamento (UE) 2024/1689". */
  act: string
  /** "art. 50, par. 1" */
  article?: string
  celex?: string
  /** Link to EUR-Lex or Normattiva. */
  url?: string
  /** The exact passage, as it appears in the official text. */
  quote?: string
  status: SourceStatus
  /** ISO date of the verification against the official text. */
  verifiedAt?: string
  /** Where the text comes from, e.g. "EUR-Lex" or "Normattiva". */
  origin?: string
  /** Where the verified wording was found when it is not the cited act, e.g. the act that amends it. */
  note?: string
}

/** The words for each status live in the `ui.sourceStatus` messages (short and long form). */
export const SOURCE_STATUSES: SourceStatus[] = ['verified', 'unverified', 'pending']

/** EUR-Lex URL for a CELEX number, in the given language. */
export function eurlexUrl(celex: string, lang: 'IT' | 'EN' = 'IT'): string {
  return `https://eur-lex.europa.eu/legal-content/${lang}/TXT/?uri=CELEX:${encodeURIComponent(celex)}`
}

/**
 * The CELEX number of the consolidated text of an act at a date, as EUR-Lex
 * names it: 32024R1689 at 2026-07-27 is 02024R1689-20260727. Undefined for an
 * act of any other shape, or a date that is not a day of the calendar, so that
 * no link is made up.
 */
export function consolidatedCelex(celex: string, date: string): string | undefined {
  const act = /^3(\d{4}[A-Z]\d{4})$/.exec(celex.trim())
  const day = /^(\d{4})-(\d{2})-(\d{2})$/.exec(date.trim())
  if (!act || !day) return undefined
  const [year, month, dayOfMonth] = [Number(day[1]), Number(day[2]), Number(day[3])]
  const d = new Date(Date.UTC(year, month - 1, dayOfMonth))
  const real = d.getUTCFullYear() === year && d.getUTCMonth() === month - 1 && d.getUTCDate() === dayOfMonth
  return real ? `0${act[1]}-${day[1]}${day[2]}${day[3]}` : undefined
}
