import { describe, it, expect, vi } from 'vitest'
import { screen, within } from '@testing-library/react'
import { renderWithIntl, MESSAGES } from '@/test/i18n'
import { LANGUAGES, LOCALES, type Language } from '@/i18n/config'
import { LONG_DATE, isoToUtcDate } from '@/i18n/format'
import { CORPUS_ACTS, CORPUS_AREAS } from '@/lib/corpus-acts'
import {
  AI_ACT_IN_FORCE,
  ANSWER_DATE_PASSAGE,
  ANSWER_PASSAGE,
  CHANGED_PROVISION,
  CHECKED_NOTE,
  EXAMPLES_CHECKED_ON,
  GDPR_IN_FORCE,
} from '@/lib/landing-examples'
import { eurlexUrl } from '@/lib/sources'

vi.mock('next/link', () => ({
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  default: ({ children, href, ...props }: any) => (
    <a href={href} {...props}>
      {children}
    </a>
  ),
}))

// The header reads the session from localStorage, which happy-dom does not
// expose as a global: an empty one stands for a visitor who is not signed in.
vi.stubGlobal('localStorage', {
  getItem: () => null,
  setItem: () => undefined,
  removeItem: () => undefined,
  clear: () => undefined,
  key: () => null,
  length: 0,
})

import Home from '@/app/page'

/** A date as the page writes it, with the ICU data of this Node. */
function longDate(iso: string, language: Language): string {
  return new Intl.DateTimeFormat(LOCALES[language], LONG_DATE).format(isoToUtcDate(iso) as Date)
}

/** The words that open the status line: "Stato al 3 dicembre 2026.", "Status on 3 December 2026." */
const STATUS_DATE = {
  it: /^Stato (al |all')\d{1,2} [a-z]+ \d{4}\.$/,
  en: /^Status on \d{1,2} [A-Z][a-z]+ \d{4}\.$/,
}

function renderLanding(language: Language = 'it') {
  return renderWithIntl(<Home />, { language })
}

describe('landing page', () => {
  it('opens with the document check, in the words of the positioning', () => {
    renderLanding()
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Controlla i riferimenti di legge dei tuoi documenti sul testo vigente.',
    )
    expect(
      screen.getByText("Norme UE e italiane, parola per parola."),
    ).toBeInTheDocument()
  })

  it('offers two actions that work today: the demo and an email', () => {
    renderLanding()
    const main = within(screen.getByRole('main'))
    const demo = main.getAllByRole('link', { name: 'Prova la demo' })
    const pilot = main.getAllByRole('link', { name: 'Scrivimi' })
    // Once in the hero and once at the bottom of the page.
    expect(demo).toHaveLength(2)
    expect(pilot).toHaveLength(2)
    for (const link of demo) expect(link).toHaveAttribute('href', '/demo')
    for (const link of pilot) expect(link.getAttribute('href')).toMatch(/^mailto:info@normaai\.org\?subject=/)
  })

  it('shows the address in clear, with a copy button, next to each mailto button, and no price', () => {
    renderLanding()
    const main = within(screen.getByRole('main'))
    // A mailto link does nothing on a computer without a mail client.
    expect(main.getAllByRole('link', { name: 'info@normaai.org' })).toHaveLength(2)
    expect(main.getAllByRole('button', { name: 'Copia l’indirizzo' })).toHaveLength(2)
    expect(main.getAllByText(/30 minuti, gratis, senza account/).length).toBeGreaterThanOrEqual(2)
    expect(screen.getByRole('main')).not.toHaveTextContent(/€|euro al mese|\/mese/)
  })

  it('gives the DPO the argument the check can back: no generative AI, no copy of the document', () => {
    renderLanding()
    const section = within(document.getElementById('come-funziona') as HTMLElement)
    expect(section.getByRole('heading', { name: 'Per il DPO: niente IA generativa, il file non resta' })).toBeInTheDocument()
    expect(
      section.getByText(
        /Il controllo non usa l'IA generativa: cerca le parole nel testo pubblicato, quindi non può inventare un articolo\. L'applicazione legge il documento in memoria e non lo conserva\..* le citazioni intere: se una citazione contiene dati personali, restano anche quelli/,
      ),
    ).toBeInTheDocument()
  })

  it('says that no server runs the weekly comparison, how to run it, and that the EU text comes late', () => {
    renderLanding()
    const watch = document.getElementById('sorveglia') as HTMLElement
    expect(watch).toHaveTextContent('Oggi nessun server è acceso: il confronto lo lanci tu, da riga di comando.')
    expect(watch).not.toHaveTextContent('lunedì mattina')
    expect(watch).toHaveTextContent('di solito arriva settimane dopo la pubblicazione della modifica in Gazzetta ufficiale')
    expect(watch).not.toHaveTextContent(/A ogni nuova versione/)
  })

  it('narrows the audience to what the check reads', () => {
    renderLanding()
    const main = screen.getByRole('main')
    expect(main).not.toHaveTextContent(/commercialisti|consulenti del lavoro/)
    expect(main).toHaveTextContent('Non legge circolari, CCNL, decreti ministeriali né provvedimenti del Garante.')
    // The owner of a company is not set against the consultant who should buy.
    expect(main).not.toHaveTextContent(/ti hanno consegnato un consulente/)
  })

  it('leads the footer with the document check', () => {
    renderLanding()
    const footer = within(screen.getByRole('contentinfo'))
    const product = footer.getByRole('heading', { name: 'Prodotto' }).parentElement as HTMLElement
    expect(within(product).getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Controlla un documento',
      'Avvisi sulle norme citate',
      'Chiedi',
      'Verifica ambito CSRD',
      'Verifica AI Act, art. 50',
      'Codex Post-Omnibus',
    ])
    expect(screen.getByRole('contentinfo')).toHaveTextContent('Il controllo dei documenti non usa l’IA generativa')
  })

  it('opens the demo from the header too', () => {
    renderLanding()
    // Desktop bar and mobile menu: both render in the test, where no stylesheet hides either.
    const header = within(screen.getByRole('banner'))
    const demo = header.getAllByRole('link', { name: 'Prova la demo' })
    expect(demo.length).toBeGreaterThan(0)
    for (const link of demo) expect(link).toHaveAttribute('href', '/demo')
    expect(header.queryByRole('link', { name: /Richiedi/ })).not.toBeInTheDocument()
  })

  it('promises no sign-up and keeps the scope checks as links of their own section', () => {
    renderLanding()
    const main = within(screen.getByRole('main'))
    const targets = main.getAllByRole('link').map((link) => link.getAttribute('href') ?? '')
    expect(targets.filter((href) => href.startsWith('/login'))).toEqual([])
    // The free checks stay, as plain links of their own section.
    const checks = within(document.getElementById('ambito') as HTMLElement).getAllByRole('link')
    expect(checks.map((link) => link.getAttribute('href'))).toEqual(['/scope-csrd.html', '/scope-aiact.html'])
    // and the dated status line leads to them as well
    expect(targets.filter((href) => href.startsWith('/scope-'))).toHaveLength(4)
  })

  it('says once, with its date, what a visitor cannot reach yet', () => {
    renderLanding()
    // "Stato all'11 novembre 2026.": whatever the day and the list that follows
    // it, one dated line in the hero and no "in development" label elsewhere.
    const dated = screen.getAllByText(STATUS_DATE.it)
    expect(dated).toHaveLength(1)
    expect(dated[0].closest('section')).toBe(screen.getByRole('heading', { level: 1 }).closest('section'))
    expect(screen.queryByText(/in sviluppo/i)).not.toBeInTheDocument()
  })

  it.each(LANGUAGES)('shows the checked note with the official wording under the highlighter (%s)', (language) => {
    renderLanding(language)
    const note = CHECKED_NOTE[language]
    const figure = screen.getByRole('figure', {
      name: language === 'it' ? 'Esempio di controllo di un documento' : 'Example of a document check',
    })
    const example = within(figure)

    // The date of the check and the text it ran on are on the page.
    expect(figure).toHaveTextContent(longDate(EXAMPLES_CHECKED_ON, language))
    expect(figure).toHaveTextContent(longDate(GDPR_IN_FORCE.asOf as string, language))
    expect(example.getByRole('link', { name: 'EUR-Lex' })).toHaveAttribute(
      'href',
      eurlexUrl(GDPR_IN_FORCE.celex, language === 'it' ? 'IT' : 'EN'),
    )

    // The note keeps its own words, wrong number included; only the law is highlighted.
    expect(figure).toHaveTextContent(note.altered.quote)
    expect(figure).toHaveTextContent(note.verified.quote)
    const marks = Array.from(figure.querySelectorAll('mark'))
    expect(marks.map((mark) => mark.textContent)).toEqual([note.altered.official])
    expect(marks[0].querySelector('strong')?.textContent).toBe(note.altered.difference.official)

    // Both outcomes, in the words of the document check.
    expect(
      example.getByText(language === 'it' ? 'Citazione diversa dal testo ufficiale' : 'Quote differs from the official text'),
    ).toBeInTheDocument()
    expect(example.getByText(language === 'it' ? 'Citazione verificata' : 'Quote verified')).toBeInTheDocument()
    expect(figure).toHaveTextContent(
      language === 'it'
        ? 'nel documento «48», nel testo ufficiale «72».'
        : 'in the document "48", in the official text "72".',
    )
  })

  it.each(LANGUAGES)('keeps the highlighter for official wording only (%s)', (language) => {
    const { container } = renderLanding(language)
    const official = [
      CHECKED_NOTE[language].altered.official,
      CHANGED_PROVISION[language].now,
      ANSWER_PASSAGE[language].quote,
      ANSWER_DATE_PASSAGE[language].quote,
    ]
    const highlighted = Array.from(container.querySelectorAll('mark'), (mark) => mark.textContent)
    expect(highlighted).toEqual(official)
  })

  it('shows the provision that changed, earlier words plain and words in force highlighted', () => {
    renderLanding()
    const figure = screen.getByRole('figure', { name: 'Esempio di una norma citata che è cambiata' })
    expect(figure).toHaveTextContent('Citazione superata')
    expect(figure).toHaveTextContent(CHANGED_PROVISION.it.before)
    expect(figure).toHaveTextContent(longDate(CHANGED_PROVISION.it.documentDate, 'it'))
    expect(figure).toHaveTextContent(longDate(AI_ACT_IN_FORCE.asOf as string, 'it'))
    expect(within(figure).getByRole('link', { name: 'EUR-Lex' })).toHaveAttribute(
      'href',
      eurlexUrl(AI_ACT_IN_FORCE.celex, 'IT'),
    )
  })

  it('marks the passages of the example answer as verified, with the date of the check', () => {
    renderLanding()
    const figure = screen.getByRole('figure', { name: 'Esempio di risposta con i passaggi di legge' })
    expect(within(figure).getAllByText('Verificata')).toHaveLength(2)
    expect(figure).toHaveTextContent(`Data della verifica: ${longDate(EXAMPLES_CHECKED_ON, 'it')}`)
    for (const link of within(figure).getAllByRole('link', { name: 'EUR-Lex' })) {
      expect(link).toHaveAttribute('href', eurlexUrl(AI_ACT_IN_FORCE.celex, 'IT'))
    }
  })

  it.each(LANGUAGES)('lists the acts of the corpus, each linked to EUR-Lex, and no national decree (%s)', (language) => {
    renderLanding(language)
    const table = screen.getByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(CORPUS_AREAS.length)
    const links = within(table).getAllByRole('link')
    expect(links.map((link) => link.getAttribute('href'))).toEqual(
      CORPUS_ACTS.map((act) => eurlexUrl(act.celex, language === 'it' ? 'IT' : 'EN')),
    )
    expect(table).not.toHaveTextContent(/D\.\s?Lgs|Legislative Decree|decreto/i)
    expect(
      screen.getByRole('heading', {
        name: language === 'it' ? `Per le risposte: ${CORPUS_ACTS.length} atti dell'Unione` : `For answers: ${CORPUS_ACTS.length} EU acts`,
      }),
    ).toBeInTheDocument()
  })

  it('counts the areas the way the table shows them', () => {
    renderLanding()
    expect(screen.getByText(new RegExp(`Una persona, ${CORPUS_AREAS.length} ambiti normativi\\.`))).toBeInTheDocument()
  })

  it('leads the audience with the consultants', () => {
    renderLanding()
    const section = screen.getByRole('heading', { name: 'Per chi lavora con documenti che citano la legge.' })
      .parentElement as HTMLElement
    const audiences = within(section).getAllByRole('heading', { level: 3 })
    expect(audiences.map((h) => h.textContent)).toEqual([
      'Consulenti che seguono molte aziende',
      "PMI e titolari d'azienda",
      'Compliance officer e uffici legali',
    ])
  })

  it('keeps the anchors the header, the footer and the /codex redirect point to', () => {
    renderLanding()
    for (const id of ['come-funziona', 'sorveglia', 'chiedi', 'fonti', 'codex', 'demo']) {
      expect(document.getElementById(id), id).not.toBeNull()
    }
  })

  it('keeps the Codex block and its form in place', () => {
    renderLanding()
    // The words of this block belong to another stream: read them from the messages.
    const messages = MESSAGES.it as unknown as {
      landing: { codex: { title: string } }
      site: { codexForm: { email: string; org: string; role: string; submit: string } }
    }
    const form = messages.site.codexForm
    const codex = within(document.getElementById('codex') as HTMLElement)
    expect(codex.getByRole('heading', { level: 2, name: messages.landing.codex.title })).toBeInTheDocument()
    expect(codex.getByRole('textbox', { name: new RegExp(form.email) })).toHaveAttribute('type', 'email')
    expect(codex.getByRole('textbox', { name: form.org })).toBeInTheDocument()
    expect(codex.getByRole('combobox', { name: form.role })).toBeInTheDocument()
    expect(codex.getByRole('button', { name: form.submit })).toHaveAttribute('type', 'submit')
  })

  it.each(LANGUAGES)('finds every message it asks for (%s)', (language) => {
    // A missing message is reported on the console and rendered as its own
    // path, e.g. "landing.hero.title".
    const errors = vi.spyOn(console, 'error').mockImplementation(() => undefined)
    try {
      const { container } = renderLanding(language)
      const missing = errors.mock.calls.map((call) => String(call[0])).filter((text) => text.includes('MISSING_MESSAGE'))
      expect(missing).toEqual([])
      expect(container.textContent).not.toMatch(/landing\.[a-zA-Z0-9]+\.[a-zA-Z0-9]+/)
    } finally {
      errors.mockRestore()
    }
  })

  it('reads the same in English', () => {
    renderLanding('en')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent(
      'Check the legal references in your documents against the text in force.',
    )
    expect(screen.getAllByText(STATUS_DATE.en)).toHaveLength(1)
    const main = within(screen.getByRole('main'))
    expect(main.getAllByRole('link', { name: 'Try the demo' })).toHaveLength(2)
    expect(main.getAllByRole('link', { name: 'Write to me' })).toHaveLength(2)
  })
})

// ─── The words of the landing block ──────────────────────────────────

type Tree = { [key: string]: string | Tree }

/** Every message of a tree with its path, e.g. "hero.title". */
function leaves(tree: Tree, prefix = ''): Array<[string, string]> {
  return Object.entries(tree).flatMap(([key, value]) => {
    const path = prefix ? `${prefix}.${key}` : key
    return typeof value === 'string' ? [[path, value] as [string, string]] : leaves(value, path)
  })
}

describe.each(LANGUAGES)('landing messages (%s)', (language) => {
  const landing = (MESSAGES[language] as unknown as { landing: Tree }).landing
  // The Codex block is written by another stream and keeps its own typography.
  const own = leaves(landing).filter(([path]) => !path.startsWith('codex.'))

  it('use plain punctuation: no long dashes, ellipsis character or curly quotes', () => {
    for (const [path, text] of own) {
      expect(text, path).not.toMatch(/[\u2013\u2014\u2026\u2018\u2019\u201C\u201D]/)
    }
  })

  it('never put an apostrophe where the message format would read it as an escape', () => {
    // In ICU messages an apostrophe right before a brace, a tag, "#" or "|" starts a quoted run.
    for (const [path, text] of own) expect(text, path).not.toMatch(/'[{}<#|]/)
  })

  it('claim nothing the product cannot show', () => {
    const forbidden =
      /nessun altro|nessuno lo fa|senza allucinazioni|garantit[oaie]\b|real[- ]time|tempo reale|no one else|nobody else|hallucination|guaranteed/i
    for (const [path, text] of own) expect(text, path).not.toMatch(forbidden)
  })

  it('keep one status line and no "in development" labels', () => {
    const status = own.filter(([, text]) => /Stato (al |all')\d|Status on \d/.test(text))
    expect(status.map(([path]) => path)).toEqual(['hero.status'])
    for (const [path, text] of own) expect(text, path).not.toMatch(/in sviluppo|in development|coming soon|prossimamente/i)
  })

  it('describe every act of the corpus', () => {
    const acts = (landing.sources as Tree).acts as Tree
    expect(Object.keys(acts).sort()).toEqual(CORPUS_ACTS.map((act) => act.celex).sort())
  })
})
