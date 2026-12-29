import { beforeEach, describe, expect, it, vi } from 'vitest'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { classifyCsrd } from '@/lib/scope/rules'

/**
 * The two static checkers decide in the browser, with a script inside the
 * page. This suite loads each page into the test DOM, runs that same script
 * and walks every verdict, so the rule logic cannot change unnoticed. The
 * lead form is never submitted: `fetch` is a spy that must stay silent.
 */

const PUBLIC = join(__dirname, '..', '..', '..', 'public')

function mount(name: string): void {
  const html = readFileSync(join(PUBLIC, name), 'utf8')
  const body = html.slice(html.indexOf('<body>') + '<body>'.length, html.indexOf('</body>'))
  // Any case and spacing of the tags, as an HTML parser reads them.
  const scripts = [...body.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script\s*>/gi)].map((m) => m[1])
  expect(scripts).toHaveLength(1)
  document.body.innerHTML = body.replace(/<script\b[^>]*>[\s\S]*?<\/script\s*>/gi, '')
  new Function(scripts[0])()
}

const $ = <T extends HTMLElement = HTMLElement>(selector: string) => document.querySelector(selector) as T
const all = (selector: string) => Array.from(document.querySelectorAll<HTMLElement>(selector))
const badge = () => $('#result .badge')?.textContent?.trim()
const resultText = () => $('#result').textContent ?? ''
const submit = () => $<HTMLFormElement>('#calc').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))

function tick(id: string, checked = true): void {
  const box = $<HTMLInputElement>(`#${id}`)
  box.checked = checked
  box.dispatchEvent(new Event('change', { bubbles: true }))
}

/** The lead form of the verdict on the page, filled in and sent. */
function sendLead(): void {
  $<HTMLInputElement>('#lead #email').value = 'ada@example.test'
  $<HTMLFormElement>('#lead').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
}

const codex = () => new Response(JSON.stringify({ download_url: '/codex-post-omnibus-2025-2029.pdf' }))

/** A request on its way: fetch answers only when the test says so. */
function holdFetch(): (response: Response) => void {
  let answer: (response: Response) => void = () => {}
  fetchSpy.mockReturnValue(new Promise<Response>((resolve) => (answer = resolve)))
  return (response) => answer(response)
}

let fetchSpy: ReturnType<typeof vi.fn>

beforeEach(() => {
  fetchSpy = vi.fn()
  vi.stubGlobal('fetch', fetchSpy)
  Element.prototype.scrollIntoView = vi.fn()
})

describe('AI Act checker verdicts', () => {
  beforeEach(() => mount('scope-aiact.html'))

  it('gives no verdict on a form nobody touched', () => {
    submit()
    expect(badge()).toBe('Nessuna risposta')
    expect($('#lead')).toBeNull()
  })

  it('says "outside article 50" only after an explicit answer', () => {
    $('.chip[data-set=""]').click()
    expect(badge()).toBe("Nessun obbligo dell'articolo 50 individuato")
    expect(all('#result .ob')).toHaveLength(0)
    expect(all('#result ul.notes li')).toHaveLength(4)
    expect(resultText()).toContain('2 dicembre 2027')
    expect(resultText()).toContain('2 agosto 2028')
    // The prohibitions of December 2026, with the limits of art. 5(1a).
    expect(resultText()).toContain('lettere b bis) e b ter)')
    expect(resultText()).toContain('chi lo usa, solo se lo usa a quel fine (art. 5, par. 1 bis)')
  })

  it.each([
    ['chat', 1, 'art. 50, par. 1', 'Obbligo del fornitore'],
    ['gen', 2, 'art. 50, par. 2', 'Obbligo del fornitore'],
    ['emo', 1, 'art. 50, par. 3', 'Obbligo del deployer'],
    ['deep', 2, 'art. 50, par. 4', 'Obbligo del deployer'],
  ])('shows the obligation and its passage of law for "%s"', (key, quotes, reference, who) => {
    tick(`q-${key}`)
    expect($(`#q-${key}`).closest('label')?.className).toBe('chk on')
    submit()
    expect(badge()).toBe('Obblighi applicabili dal 2 agosto 2026')
    expect(all('#result .ob')).toHaveLength(1)
    expect(all('#result figure.law mark')).toHaveLength(quotes)
    expect($('#result .ob .badge').textContent).toBe(who)
    expect($('#result figure.law figcaption').textContent).toContain(reference)
    expect($('#result figure.law a').getAttribute('href')).toBe(
      'https://eur-lex.europa.eu/legal-content/IT/TXT/?uri=CELEX:02024R1689-20260727',
    )
  })

  it('names 2 December 2026 for generative systems already on the market', () => {
    tick('q-gen')
    submit()
    expect(resultText()).toContain('entro il 2 dicembre 2026')
    expect(resultText()).toContain('art. 111, par. 4')
  })

  it('lists the four obligations together, with sanctions, the Italian authorities and what is not applicable yet', () => {
    for (const key of ['chat', 'gen', 'emo', 'deep']) tick(`q-${key}`)
    submit()
    expect(all('#result .ob')).toHaveLength(4)
    expect(all('#result figure.law')).toHaveLength(6)
    expect(resultText()).toContain('15 milioni di euro')
    expect(resultText()).toContain('legge 23 settembre 2025, n. 132')
    expect($('#result .later').textContent).toContain('regolamento (UE) 2026/1744')
  })

  // Regulation (EU) 2024/1689, consolidated text of 27 July 2026.
  it('says who is the provider of a system made to order', () => {
    tick('q-chat')
    submit()
    expect(resultText()).toContain('il fornitore sei tu (art. 3, punto 3)')
    expect(resultText()).toContain('spunta anche la seconda casella')
  })

  it.each([
    ['q-gen', 'lettere b bis) e b ter)'],
    ['q-deep', 'lettere b bis) e b ter)'],
    ['q-emo', 'dedurre razza, opinioni politiche'],
  ])('names the prohibitions next to the situation they concern: %s', (box, words) => {
    tick(box)
    submit()
    expect(resultText()).toContain(words)
  })

  it('gives the lower ceiling to small mid-caps too, and the Italian decree on sanctions', () => {
    tick('q-chat')
    submit()
    expect(resultText()).toContain('piccole imprese a media capitalizzazione')
    expect(resultText()).toContain('D.Lgs. 7 ottobre 2026, n. 179')
  })

  it('follows the examples, and an emptied form after an answer is an answer', () => {
    $('.chip[data-set="chat"]').click()
    expect(all('#result .ob')).toHaveLength(1)
    $('.chip[data-set="chat,gen"]').click()
    expect(all('#result .ob')).toHaveLength(2)
    tick('q-chat', false)
    tick('q-gen', false)
    submit()
    expect(badge()).toBe("Nessun obbligo dell'articolo 50 individuato")
  })

  it('offers the lead form with a real verdict and sends nothing by itself', () => {
    $('.chip[data-set="chat,gen"]').click()
    expect($('#lead #org')).not.toBeNull()
    expect($<HTMLInputElement>('#lead #email').type).toBe('email')
    expect($<HTMLInputElement>('#lead #contact_time').name).toBe('contact_time')
    expect($<HTMLInputElement>('#lead #marketing_consent').type).toBe('checkbox')
    expect($<HTMLInputElement>('#lead #marketing_consent').checked).toBe(false)
    expect(resultText()).toContain('30 minuti')
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  it('sends the consent as it is: false unless the box is ticked', async () => {
    fetchSpy.mockResolvedValue(new Response(JSON.stringify({ download_url: '/codex-post-omnibus-2025-2029.pdf' })))
    $('.chip[data-set="chat"]').click()
    const send = () => {
      $<HTMLInputElement>('#lead #email').value = 'ada@example.test'
      $<HTMLFormElement>('#lead').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    }
    send()
    expect(JSON.parse(fetchSpy.mock.calls[0][1].body)).toMatchObject({
      email: 'ada@example.test',
      source: 'aiact_checker:in:chat',
      marketing_consent: false,
    })
    $('.chip[data-set="chat"]').click()
    $<HTMLInputElement>('#lead #marketing_consent').checked = true
    send()
    expect(JSON.parse(fetchSpy.mock.calls[1][1].body)).toMatchObject({ marketing_consent: true })
  })

  // A verdict answers the boxes ticked when it was given: at the first change
  // the verdict and its form go, so that the form cannot send old answers
  // (customer test of 15/12/2026).
  describe('answers changed after a verdict', () => {
    it('takes the verdict and its form away when a box changes, and sends only the new answers', () => {
      fetchSpy.mockResolvedValue(codex())
      $('.chip[data-set="chat"]').click()
      expect(all('#result .ob')).toHaveLength(1)
      tick('q-chat', false)
      expect(badge()).toBe('Risposte cambiate')
      expect(resultText()).toBe('Risposte cambiateHai cambiato le risposte: premi Verifica gli obblighi per vedere il risultato aggiornato.')
      expect($('#lead')).toBeNull()
      expect(Element.prototype.scrollIntoView).toHaveBeenCalledTimes(1)
      tick('q-emo')
      expect($('#q-emo').closest('label')?.className).toBe('chk on')
      expect(badge()).toBe('Risposte cambiate')
      submit()
      expect($('#result .ob .badge').textContent).toBe('Obbligo del deployer')
      sendLead()
      expect(JSON.parse(fetchSpy.mock.calls[0][1].body)).toMatchObject({ source: 'aiact_checker:in:emo' })
    })

    it('reacts to the input event as well', () => {
      $('.chip[data-set="chat,gen"]').click()
      $('#q-deep').dispatchEvent(new Event('input', { bubbles: true }))
      expect(badge()).toBe('Risposte cambiate')
    })

    it('leaves the request for an answer while the boxes are ticked', () => {
      submit()
      tick('q-chat')
      expect(badge()).toBe('Nessuna risposta')
    })

    it('does not put the old answers in the email when a request on its way fails', async () => {
      const answer = holdFetch()
      $('.chip[data-set="chat"]').click()
      sendLead()
      tick('q-emo')
      expect(badge()).toBe('Risposte cambiate')
      expect($('#result #cta.sending')).not.toBeNull()
      answer(new Response('', { status: 503 }))
      await vi.waitFor(() => expect($('#lead-msg').className).toBe('fine err'))
      expect($('#lead-msg').textContent).toBe(
        'Invio non riuscito. Scrivimi a info@normaai.org, oppure premi Verifica gli obblighi e invia la richiesta dal risultato aggiornato.',
      )
      expect($('#lead-msg a').getAttribute('href')).toBe('mailto:info@normaai.org')
      expect($<HTMLButtonElement>('#lead button').disabled).toBe(true)
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })
  })
})

describe('CSRD checker verdicts', () => {
  beforeEach(() => mount('scope-csrd.html'))

  function check(employees: string, revenue: string, opts: { listed?: boolean; wave1?: boolean } = {}): void {
    $<HTMLInputElement>('#emp').value = employees
    $<HTMLInputElement>('#rev').value = revenue
    $<HTMLInputElement>('#listed').checked = Boolean(opts.listed)
    $<HTMLInputElement>('#wave1').checked = Boolean(opts.wave1)
    submit()
  }

  it('asks for the two numbers when they are missing or not numbers', () => {
    submit()
    expect(badge()).toBe('Dati mancanti')
    check('  ', '10')
    expect(badge()).toBe('Dati mancanti')
    // Letters are not an empty field: the page says which text it cannot read.
    check('abc', '10')
    expect(badge()).toBe('Numeri da controllare')
    expect(resultText()).toContain('non riesco a leggere «abc» come numero')
    expect($('#lead')).toBeNull()
  })

  // Both thresholds must be EXCEEDED (more than 1,000 employees and more than
  // EUR 450 million), one alone or a value close to a threshold is the
  // borderline band. The label says which of the three it is: a company with
  // 1,200 employees and EUR 5 million was told "close to the border".
  it.each([
    ['600', '120', 'Fuori ambito'],
    ['100', '10', 'Fuori ambito'],
    ['849', '379', 'Fuori ambito'],
    ['1500', '620', 'In ambito'],
    ['1001', '450,1', 'In ambito'],
    ['1000', '450', 'Fuori ambito oggi, vicino al confine'],
    ['1001', '450', 'Fuori ambito oggi, vicino al confine'],
    ['1200', '380', 'Fuori ambito oggi, vicino al confine'],
    ['900', '500', 'Fuori ambito oggi, vicino al confine'],
    ['850', '100', 'Fuori ambito oggi, vicino a una soglia'],
    ['100', '380', 'Fuori ambito oggi, vicino a una soglia'],
    ['3000', '100', 'Fuori ambito oggi, una soglia superata'],
    ['1200', '5', 'Fuori ambito oggi, una soglia superata'],
    ['12', '460', 'Fuori ambito oggi, una soglia superata'],
  ])('%s employees and %s million: %s', (employees, revenue, expected) => {
    check(employees, revenue)
    expect(badge()).toBe(expected)
  })

  // A listed company with 120 employees and EUR 30 million was told "close to the
  // border": it is not. What it needs is the note on the text of the Italian decree.
  it('does not call a small listed company borderline, and tells it what the decree still says', () => {
    check('120', '30', { listed: true })
    expect(badge()).toBe('Fuori ambito')
    expect(resultText()).toContain('piccole e medie imprese quotate')
    check('120', '30')
    expect(resultText()).not.toContain('piccole e medie imprese quotate')
    check('900', '100', { listed: true })
    expect(badge()).toBe('Fuori ambito oggi, vicino a una soglia')
    expect(resultText()).toContain('piccole e medie imprese quotate')
  })

  // Directive 2013/34/EU, art. 40 bis: the subsidiary or branch of a group from outside
  // the Union may have to publish below the thresholds of art. 19 bis.
  it.each([
    ['400', '250'],
    ['1200', '380'],
    ['1500', '620'],
  ])('tells %s employees and %s million about groups from third countries', (employees, revenue) => {
    check(employees, revenue)
    const note = all('#result ul.notes li').find((el) => el.textContent?.startsWith('Gruppi di paesi terzi.'))
    expect(note?.textContent).toContain('200 milioni')
    expect(note?.textContent).toContain('1° gennaio 2028')
    expect(note?.textContent).toContain('art. 40 bis')
    expect(note?.textContent).toContain('nessuna per la società figlia, se è una grande impresa o una PMI quotata')
    expect(resultText()).not.toContain('non ti riguarda')
  })

  it('says which legal forms the rule covers, next to the form', () => {
    const hint = $('#calc-h').parentElement?.querySelector('.hint')?.textContent
    expect(hint).toContain('Fondazioni, associazioni ed enti pubblici di regola non rientrano')
    expect(hint).toContain("vale per le imprese con sede nell'Unione")
  })

  // The rule is written twice: the page is a file on its own, with no imports.
  it('gives the answer of the scope check of the demo, on both sides of every number', () => {
    const badges = {
      in: 'In ambito',
      filo: /^Fuori ambito oggi, (vicino al confine|una soglia superata|vicino a una soglia)$/,
      out: 'Fuori ambito',
    }
    for (const employees of [1, 120, 849, 850, 999, 1000, 1001, 1200, 1201, 5000]) {
      for (const millions of [1, 30, 379, 380, 449, 450, 451, 550, 551, 900]) {
        for (const listed of [false, true]) {
          check(String(employees), String(millions), { listed })
          const expected = badges[classifyCsrd(employees, millions * 1_000_000)]
          const where = `${employees} employees, ${millions} million, listed: ${listed}`
          if (typeof expected === 'string') expect(badge(), where).toBe(expected)
          else expect(badge(), where).toMatch(expected)
        }
      }
    }
  })

  it('explains which threshold is exceeded', () => {
    check('1200', '380')
    expect($('#result .v-body').textContent).toContain('soglia dei dipendenti ma non quella dei ricavi')
    expect(resultText()).not.toContain('Richieste dei clienti')
    check('900', '500')
    expect($('#result .v-body').textContent).toContain('soglia dei ricavi ma non quella dei dipendenti')
    expect(resultText()).toContain('Richieste dei clienti')
    check('900', '100')
    expect($('#result .v-body').textContent).toContain('dovresti superare insieme 1.000 dipendenti medi e 450 milioni')
  })

  it('reads Italian number formats and shows them grouped', () => {
    check('1.200', '380,5')
    const values = all('#result .axis .val').map((el) => el.textContent?.trim())
    expect(values[0]).toMatch(/^1[.,]200$/)
    expect(values[1]).toMatch(/^380[.,]5 milioni di euro$/)
  })

  it('adds the due diligence note only above its own thresholds', () => {
    check('6000', '2000')
    expect(badge()).toBe('In ambito')
    expect(resultText()).toContain('Attenzione alla CSDDD')
    check('5000', '2000')
    expect(resultText()).not.toContain('Attenzione alla CSDDD')
  })

  it('quotes the directive and dates what it says', () => {
    check('1500', '620')
    expect($('#result figure.law mark').textContent).toContain('superiori a 450')
    expect($('#result figure.law figcaption').textContent).toContain('art. 19 bis, par. 1')
    expect(resultText()).toContain('1° gennaio 2027')
    check('600', '120')
    expect(resultText()).toContain('art. 17, comma 3-bis')
    expect(resultText()).toContain('26 luglio 2029')
    expect($('#asof-line').textContent).toContain("Aggiornato al 28 dicembre 2026")
  })

  it('has a note for those who already report, different in and out of scope', () => {
    check('1500', '620', { wave1: true })
    expect(resultText()).toContain('Continui senza interruzione')
    check('1200', '380', { wave1: true })
    expect(resultText()).toContain('possibilità di esentare')
    // The Italian exclusion covers the financial years that start in 2026 and 2027 only.
    for (const [employees, revenue] of [['1200', '380'], ['700', '200']]) {
      check(employees, revenue, { wave1: true })
      expect(resultText()).toContain("per l'esercizio iniziato nel 2025 l'obbligo di chi rendicontava già resta")
      expect(resultText()).not.toMatch(/oggi sei fuori dall'obbligo/i)
      check(employees, revenue)
      expect(resultText()).not.toContain('esercizio iniziato nel 2025')
    }
  })

  it('does not say that the due diligence directive covers large companies only', () => {
    check('600', '120')
    expect(resultText()).toContain('la capogruppo di un gruppo che raggiunge queste soglie')
    expect(resultText()).not.toContain('Si applica direttamente solo')
  })

  it('follows the three examples and sends nothing by itself', () => {
    $('.chip[data-e="600"]').click()
    expect(badge()).toBe('Fuori ambito')
    $('.chip[data-e="1200"]').click()
    expect(badge()).toBe('Fuori ambito oggi, vicino al confine')
    $('.chip[data-e="1500"]').click()
    expect(badge()).toBe('In ambito')
    expect($<HTMLInputElement>('#lead #contact_time').name).toBe('contact_time')
    expect(resultText()).toContain('30 minuti')
    expect(fetchSpy).not.toHaveBeenCalled()
  })

  // A number is read only when its form is clear. When it may mean different
  // things the page gives no verdict: it lists the readings, each with the
  // number to write (customer test of 15/12/2026: "380.000.000" in the field
  // of millions gave "In ambito").
  const NEAR = 'Fuori ambito oggi, vicino al confine'
  const ONE = 'Fuori ambito oggi, una soglia superata'
  const CLOSE_TO_ONE = 'Fuori ambito oggi, vicino a una soglia'

  describe('reading the numbers', () => {
    const VERDICTS = ['In ambito', NEAR, ONE, CLOSE_TO_ONE, 'Fuori ambito']
    const lines = () => all('#result .v-body').map((el) => el.textContent ?? '')
    const shown = () => all('#result .axis .val').map((el) => el.textContent?.trim())
    const proposals = () => all('#result .v-body strong').map((el) => el.textContent ?? '')

    const BILLIONS_OR_MILLIONS = 'Se sono 380 miliardi di euro, scrivi 380.000 milioni; se sono 380 milioni di euro, scrivi 380.'
    it.each([
      ['1200', '380.000.000', BILLIONS_OR_MILLIONS],
      ['1200', '380000000', BILLIONS_OR_MILLIONS],
      ['1200', '380 000 000', BILLIONS_OR_MILLIONS],
      ['1200', '380\u00a0000\u00a0000', BILLIONS_OR_MILLIONS],
      ['1200', '380\u2009000\u2009000', BILLIONS_OR_MILLIONS],
      ['1200', '380\u2007000\u2007000', BILLIONS_OR_MILLIONS],
      ['1200', '380\u202f000\u202f000', BILLIONS_OR_MILLIONS],
      ['1200', '380.000.000,00', BILLIONS_OR_MILLIONS],
      ['1200', '380,000,000', BILLIONS_OR_MILLIONS],
      ['1200', '€ 380.000.000', 'Se sono 380 milioni di euro, scrivi 380.'],
      ['1200', '380.000.000 euro', 'Se sono 380 milioni di euro, scrivi 380.'],
      ['1500', '1,200,000,000', 'Se sono 1,2 miliardi di euro, scrivi 1.200 milioni.'],
      ['20', '2.500.000', 'Se sono 2,5 miliardi di euro, scrivi 2.500 milioni; se sono 2,5 milioni di euro, scrivi 2,5.'],
      [
        '20',
        '450.000',
        'Se sono 450 miliardi di euro, scrivi 450.000 milioni; se sono 450 milioni di euro, scrivi 450; se sono 450.000 euro, scrivi 0,45.',
      ],
      [
        '1500',
        '620.000',
        'Se sono 620 miliardi di euro, scrivi 620.000 milioni; se sono 620 milioni di euro, scrivi 620; se sono 620.000 euro, scrivi 0,62.',
      ],
      ['1500', '450.040.000', 'Se sono 450,04 miliardi di euro, scrivi 450.040 milioni; se sono 450,04 milioni di euro, scrivi 450,04.'],
      ['1500', '45.000.000.000', 'Se sono 45 miliardi di euro, scrivi 45.000 milioni.'],
      ['20', '450.000 euro', 'Se sono 450.000 euro, scrivi 0,45.'],
      ['1500', '1.234.000', 'Se sono 1.234 milioni di euro, scrivi 1.234 milioni; se sono 1.234.000 euro, scrivi 1,2340.'],
      [
        '1500',
        '10.000',
        'Se sono 10 miliardi di euro, scrivi 10.000 milioni; se sono 10 milioni di euro, scrivi 10; se sono 10.000 euro, scrivi 0,01.',
      ],
      ['1500', '1.000.000', 'Se sono 1 miliardo di euro, scrivi 1.000 milioni; se sono 1 milione di euro, scrivi 1.'],
      ['1500', '1,200', 'Se sono 1,2 miliardi di euro, scrivi 1.200 milioni; se sono 1,2 milioni di euro, scrivi 1,2.'],
      [
        '20',
        '1,200',
        'Se sono 1,2 miliardi di euro, scrivi 1.200 milioni; se sono 1,2 milioni di euro, scrivi 1,2; se sono 1.200 euro, scrivi 0,0012.',
      ],
      [
        '1500',
        '380,000',
        'Se sono 380 miliardi di euro, scrivi 380.000 milioni; se sono 380 milioni di euro, scrivi 380; se sono 380.000 euro, scrivi 0,38.',
      ],
      ['1500', '1,200 mln', 'Se sono 1,2 miliardi di euro, scrivi 1.200 milioni; se sono 1,2 milioni di euro, scrivi 1,2.'],
      ['1500', '450,000 mila', 'Se sono 450 milioni di euro, scrivi 450; se sono 450.000 euro, scrivi 0,45.'],
      // From a thousand to ten thousand, for a company of up to 1,000 employees
      // or with "euro" written: the accounts may be in thousands of euros.
      ['600', '5.000', 'Se sono 5 miliardi di euro, scrivi 5.000 milioni; se sono 5 milioni di euro, scrivi 5; se sono 5.000 euro, scrivi 0,005.'],
      ['600', '5.000 euro', 'Se sono 5 miliardi di euro, scrivi 5.000 milioni; se sono 5 milioni di euro, scrivi 5; se sono 5.000 euro, scrivi 0,005.'],
      ['1500', '5.000 euro', 'Se sono 5 miliardi di euro, scrivi 5.000 milioni; se sono 5 milioni di euro, scrivi 5; se sono 5.000 euro, scrivi 0,005.'],
      ['1500', '5.000 €', 'Se sono 5 miliardi di euro, scrivi 5.000 milioni; se sono 5 milioni di euro, scrivi 5; se sono 5.000 euro, scrivi 0,005.'],
      // A reading with more than nine decimals is left out; an amount is said
      // in billions only when no decimal is lost.
      ['600', '12.345,6789', 'Se sono 12,3456789 miliardi di euro, scrivi 12.345,6789 milioni; se sono 12,3456789 milioni di euro, scrivi 12,3456789.'],
      ['600', '1.500,0000001', 'Se sono 1.500,0000001 milioni di euro, scrivi 1.500,0000001 milioni.'],
      // The euros with no error of the product: 8.326.000, not 8.326.000,000000001.
      ['600', '8,326 milioni', 'Se sono 8.326 milioni di euro, scrivi 8.326 milioni; se sono 8.326.000 euro, scrivi 8,3260.'],
      [
        '600',
        '1.200',
        'Se sono 1,2 miliardi di euro, scrivi 1.200 milioni; se sono 1,2 milioni di euro, scrivi 1,2; se sono 1.200 euro, scrivi 0,0012.',
      ],
      // The edges of the scale, with no word of scale: revenue of 1.000, and 1,000 employees.
      // Their other sides, 999 and 1,001, are among the numbers read.
      ['600', '1.000', 'Se sono 1 miliardo di euro, scrivi 1.000 milioni; se sono 1 milione di euro, scrivi 1; se sono 1.000 euro, scrivi 0,001.'],
      ['1000', '5.000', 'Se sono 5 miliardi di euro, scrivi 5.000 milioni; se sono 5 milioni di euro, scrivi 5; se sono 5.000 euro, scrivi 0,005.'],
    ])('asks how to read %s employees and revenue of %s', (employees, revenue, readings) => {
      check(employees, revenue)
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([`Ricavi: non so come leggere «${revenue}» nel campo dei milioni di euro. ${readings}`])
      expect($('#result .axis')).toBeNull()
      expect($('#lead')).toBeNull()
    })

    it.each(['1.200 miliardi', '2.000.000 milioni', '1.000.000 milioni', '12345678901234567890', '1.000.000.000.000,0001'])(
      'says that %s would be a thousand billion euros or more',
      (revenue) => {
        check('1500', revenue)
        expect(badge()).toBe('Numeri da controllare')
        expect(lines()).toEqual([
          `Ricavi: «${revenue}» vorrebbe dire almeno mille miliardi di euro. Controlla il numero e l'unità: il campo vuole i milioni di euro.`,
        ])
      },
    )

    // The page shows every decimal it reads, and compares with the thresholds
    // the number it shows: nine decimals at most (third review of 16/12/2026).
    it.each([
      ['1500', '450,0000000001'],
      ['1500', '450.000.000,0004 euro'],
      ['600', '12.345,6789 euro'],
      ['1500', '0,0000000001'],
      // Read as written it is too big; in thousands of euros or in euros, too fine.
      ['600', '12.345.678,0000001'],
      // Just below the limit: too many decimals, not too big (fifth review),
      // also in thousands and in billions (sixth review).
      ['1500', '999.999,9999999999 milioni'],
      ['600', '999.999.999.999,9999'],
      ['1500', '999.999.999,9999999 mila'],
      ['1500', '999,9999999999999 miliardi'],
    ])('asks for fewer decimals than %s employees and revenue of %s', (employees, revenue) => {
      check(employees, revenue)
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([
        `Ricavi: «${revenue}» ha troppi decimali. Scrivi i milioni di euro con al massimo sei decimali: per esempio 380 oppure 380,5.`,
      ])
      expect($('#result .axis')).toBeNull()
      expect($('#lead')).toBeNull()
    })

    it.each(['850,0000000001', '999.999,9999999999', '999,9999999999999 mila'])('asks for fewer decimals in the employees %s', (employees) => {
      check(employees, '620')
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([
        `Dipendenti: «${employees}» ha troppi decimali. Scrivi il numero medio dei dipendenti con al massimo due decimali: per esempio 850 oppure 850,5.`,
      ])
    })

    it.each(['-620', '6e2', '380 mln 500', '1 miliardo 200 milioni', 'ricavi 380'])('does not guess revenue of %s', (revenue) => {
      check('1500', revenue)
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([
        `Ricavi: non riesco a leggere «${revenue}» come numero. Scrivi i milioni di euro in cifre, con la virgola per i decimali: per esempio 380 oppure 380,5.`,
      ])
      expect($('#lead')).toBeNull()
    })

    it.each([
      ['1,200', 'Scrivi 1.200 oppure 1,2.'],
      ['12,345', 'Scrivi 12.345 oppure 12,3450.'],
    ])('asks which comma the employees %s were written with', (employees, write) => {
      check(employees, '620')
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([
        `Dipendenti: non so come leggere «${employees}»: la virgola separa le migliaia, come in inglese, o i decimali, come in italiano? ${write}`,
      ])
    })

    it.each(['-1200', '1200.500', '1.200 euro'])('does not guess %s employees', (employees) => {
      check(employees, '620')
      expect(lines()).toEqual([
        `Dipendenti: non riesco a leggere «${employees}» come numero. Scrivi il numero medio dei dipendenti in cifre, con il punto per le migliaia: per esempio 850 oppure 1.200.`,
      ])
    })

    it.each(['380.000.000', '5.000.000', '1.000.000', '1.000.000,0000000001'])('asks about %s employees, more than any company has', (employees) => {
      check(employees, '30')
      expect(lines()).toEqual([
        `Dipendenti: «${employees}» sarebbero almeno un milione di persone. Scrivi il numero medio dei dipendenti, per esempio 850; se hai scambiato i campi, i ricavi vanno nel secondo.`,
      ])
    })

    it.each([
      ['1500', '90.000 milioni', 'In ambito', '1.500', '90.000'],
      ['1500', '1,2 miliardi', 'In ambito', '1.500', '1.200'],
      ['1500', '1,2mld', 'In ambito', '1.500', '1.200'],
      ['1500', '1.2 mld', 'In ambito', '1.500', '1.200'],
      ['1500', '1,2 mld.', 'In ambito', '1.500', '1.200'],
      ['1500', '1.2bn', 'In ambito', '1.500', '1.200'],
      ['1500', '0,62 miliardi', 'In ambito', '1.500', '620'],
      ['1500', '1,200 miliardi', 'In ambito', '1.500', '1.200'],
      ['20', '450 mila', 'Fuori ambito', '20', '0,45'],
      ['20', '450mila', 'Fuori ambito', '20', '0,45'],
      ['1200', '380 mln', NEAR, '1.200', '380'],
      ['1200', '380mln', NEAR, '1.200', '380'],
      ['1200', '380 mln.', NEAR, '1.200', '380'],
      ['1200', '380 milioni di euro', NEAR, '1.200', '380'],
      ['1200', '380 m', NEAR, '1.200', '380'],
      ['1500', '620 M€', 'In ambito', '1.500', '620'],
      ['1500', '620 meur', 'In ambito', '1.500', '620'],
      ['1500', '620k', ONE, '1.500', '0,62'],
      ['1500', '620 k€', ONE, '1.500', '0,62'],
      ['1500', '0.450', ONE, '1.500', '0,45'],
      ['1500', '0.620', ONE, '1.500', '0,62'],
      ['1500', '0,450', ONE, '1.500', '0,45'],
      ['1500', "1'200", 'In ambito', '1.500', '1.200'],
      ['1500', '1\u2019200,5', 'In ambito', '1.500', '1.200,5'],
      ['1500', '380.', NEAR, '1.500', '380'],
      ['1500', '9.999', 'In ambito', '1.500', '9.999'],
      ['1500', '5.000', 'In ambito', '1.500', '5.000'],
      ['1500', '450,000000001', 'In ambito', '1.500', '450,000000001'],
      ['1200', '0,000000001', ONE, '1.200', '0,000000001'],
      ['600', '5.000 milioni', ONE, '600', '5.000'],
      ['1500', '620.5', 'In ambito', '1.500', '620,5'],
      ['1500', '620.50', 'In ambito', '1.500', '620,5'],
      ['1500', '1.20', ONE, '1.500', '1,2'],
      ['1200', '450,04', 'In ambito', '1.200', '450,04'],
      ['1,5 mila', '620', 'In ambito', '1.500', '620'],
      ['1,500 mila', '620', 'In ambito', '1.500', '620'],
      ['1.2k', '620', 'In ambito', '1.200', '620'],
      ['999.999', '620', 'In ambito', '999.999', '620'],
      ['1200 dipendenti', '620', 'In ambito', '1.200', '620'],
      ['circa 1.200', '620', 'In ambito', '1.200', '620'],
      ['ca. 1.200', '620', 'In ambito', '1.200', '620'],
      ['1.200 addetti', '620', 'In ambito', '1.200', '620'],
      ['1.200 ULA', '620', 'In ambito', '1.200', '620'],
      ['1.200 dip.', '620', 'In ambito', '1.200', '620'],
      ["1'200", '620', 'In ambito', '1.200', '620'],
      ['1.000,4', '300', ONE, '1.000,4', '300'],
      // A unit moves the decimals: «miliardi» takes three off the revenue and «mila» three off the
      // employees. Ten written, seven read: the limit of nine counts them in the unit read.
      ['1500', '0,1234567891 miliardi', ONE, '1.500', '123,4567891'],
      ['0,1234567891 mila', '620', ONE, '123,4567891', '620'],
      // The other sides of the edges of the scale: revenue of 999, and 1,001 employees.
      ['600', '999', ONE, '600', '999'],
      ['1001', '5.000', 'In ambito', '1.001', '5.000'],
    ])('reads %s employees and revenue of %s', (employees, revenue, verdict, emp, rev) => {
      check(employees, revenue)
      expect(badge()).toBe(verdict)
      expect(shown()).toEqual([emp, `${rev} milioni di euro`])
    })

    it('reads back every number it proposes with no other question, whatever the employees', () => {
      const asked = [
        ['1500', '380.000.000'],
        ['20', '450.000'],
        ['20', '2.500.000'],
        ['1500', '1.234.000'],
        ['1500', '450.040.000'],
        ['1500', '45.000.000.000'],
        ['1500', '10.000'],
        ['1500', '1.000.000'],
        ['20', '1,200'],
        ['1500', '380,000'],
        ['1500', '450,000 mila'],
        ['20', '450.000 euro'],
        ['1500', '1,200,000,000'],
        ['600', '5.000'],
        ['600', '9.999'],
        ['1500', '5.000 euro'],
        ['600', '12.345,6789'],
        ['600', '1.500,0000001'],
        ['1,200', '620'],
        ['12,345', '620'],
      ]
      for (const [employees, revenue] of asked) {
        check(employees, revenue)
        const revenueAsked = !employees.includes(',')
        const tries = proposals()
        expect(tries.length, `${employees} | ${revenue}`).toBeGreaterThan(0)
        for (const p of tries) {
          // The number as the page shows it: no unit, no trailing zero.
          const value = p.replace(/ milioni$/, '').replace(/(,\d*?)0+$/, '$1')
          for (const other of revenueAsked ? ['600', '1500'] : ['620']) {
            if (revenueAsked) check(other, p)
            else check(p, other)
            expect(VERDICTS, `${employees} | ${revenue}: ${p} with ${other}`).toContain(badge())
            expect(shown()[revenueAsked ? 1 : 0]).toBe(revenueAsked ? `${value} milioni di euro` : value)
          }
        }
      }
    })

    it('lists every number to check, and the one missing', () => {
      check('380.000.000', '1,200')
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toHaveLength(2)
      expect(lines()[0]).toContain('Dipendenti: «380.000.000» sarebbero almeno un milione di persone.')
      expect(lines()[1]).toContain('Ricavi: non so come leggere «1,200» nel campo dei milioni di euro.')
      check('1,200', '')
      expect(badge()).toBe('Numeri da controllare')
      expect(lines()).toEqual([
        'Dipendenti: non so come leggere «1,200»: la virgola separa le migliaia, come in inglese, o i decimali, come in italiano? Scrivi 1.200 oppure 1,2.',
        "Inserisci il numero di dipendenti e i ricavi netti (in milioni di euro) per calcolare l'ambito.",
      ])
      check('', '5.000')
      expect(lines()).toHaveLength(2)
      expect(lines()[0]).toContain('Ricavi: non so come leggere «5.000»')
    })

    it('shows what was written as text, never as markup', () => {
      check('1500', '<b>1</b>')
      expect(lines()).toEqual([
        'Ricavi: non riesco a leggere «<b>1</b>» come numero. Scrivi i milioni di euro in cifre, con la virgola per i decimali: per esempio 380 oppure 380,5.',
      ])
      expect($('#result .v-body b')).toBeNull()
    })
  })

  // A verdict answers the numbers it was given: at the first change the
  // verdict and its form go, so that the form cannot send old answers
  // (customer test of 15/12/2026).
  describe('answers changed after a verdict', () => {
    function type(id: string, value: string, inputType = 'insertText'): void {
      const field = $<HTMLInputElement>(`#${id}`)
      field.value = value
      field.dispatchEvent(new InputEvent('input', { bubbles: true, inputType }))
    }
    const CHANGED = "Risposte cambiateHai cambiato le risposte: premi Verifica l'ambito per vedere il risultato aggiornato."

    it.each(['insertText', 'insertFromPaste', 'historyUndo'])('takes the verdict and its form away at the first change (%s)', (inputType) => {
      $('.chip[data-e="1500"]').click()
      expect(badge()).toBe('In ambito')
      type('emp', '30', inputType)
      expect(resultText()).toBe(CHANGED)
      expect($('#lead')).toBeNull()
      expect(Element.prototype.scrollIntoView).toHaveBeenCalledTimes(1)
      type('emp', '300')
      expect(resultText()).toBe(CHANGED)
    })

    it('reacts to the two boxes, not to the email form', () => {
      check('1500', '620')
      const email = $<HTMLInputElement>('#lead #email')
      email.value = 'ada'
      email.dispatchEvent(new Event('input', { bubbles: true }))
      expect(badge()).toBe('In ambito')
      tick('wave1')
      expect(badge()).toBe('Risposte cambiate')
      check('1500', '620')
      tick('listed')
      expect(badge()).toBe('Risposte cambiate')
    })

    it('gives the new verdict on request, and its form sends the new answers', () => {
      fetchSpy.mockResolvedValue(codex())
      $('.chip[data-e="1500"]').click()
      type('emp', '30')
      submit()
      expect(badge()).toBe(ONE)
      sendLead()
      expect(JSON.parse(fetchSpy.mock.calls[0][1].body)).toMatchObject({ source: 'scope_checker:filo' })
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })

    it('goes back to the same answers only on request', () => {
      $('.chip[data-e="1500"]').click()
      type('emp', '30')
      type('emp', '1500')
      expect(badge()).toBe('Risposte cambiate')
      submit()
      expect(badge()).toBe('In ambito')
    })

    it('leaves a box with no verdict while the numbers are being fixed', () => {
      check('1200', '380.000.000')
      type('rev', '380')
      expect(badge()).toBe('Numeri da controllare')
      submit()
      expect(badge()).toBe(NEAR)
      check('', '')
      type('emp', '1')
      expect(badge()).toBe('Dati mancanti')
    })

    it('drops the form of a request that failed before the change', async () => {
      fetchSpy.mockResolvedValue(new Response('', { status: 503 }))
      $('.chip[data-e="1500"]').click()
      sendLead()
      await vi.waitFor(() => expect($<HTMLButtonElement>('#lead button').disabled).toBe(false))
      type('emp', '30')
      expect($('#lead')).toBeNull()
    })

    it('keeps a request that arrived, with the link to the Codex', async () => {
      fetchSpy.mockResolvedValue(codex())
      $('.chip[data-e="1500"]').click()
      sendLead()
      await vi.waitFor(() => expect($('#cta').classList.contains('done')).toBe(true))
      type('emp', '30')
      expect(badge()).toBe('Risposte cambiate')
      expect($('#result #cta.done #dl')).not.toBeNull()
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })

    it('keeps a request on its way, and shows how it ends', async () => {
      const answer = holdFetch()
      $('.chip[data-e="1500"]').click()
      sendLead()
      type('emp', '30')
      expect(badge()).toBe('Risposte cambiate')
      expect($('#result #cta.sending')).not.toBeNull()
      answer(codex())
      await vi.waitFor(() => expect($('#result #cta.old.done #dl')).not.toBeNull())
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })

    it('does not send the old answers again when a request on its way fails', async () => {
      const answer = holdFetch()
      $('.chip[data-e="1500"]').click()
      sendLead()
      type('emp', '30')
      answer(new Response('', { status: 503 }))
      await vi.waitFor(() => expect($('#lead-msg').className).toBe('fine err'))
      expect($('#lead-msg').textContent).toBe(
        "Invio non riuscito. Scrivimi a info@normaai.org, oppure premi Verifica l'ambito e invia la richiesta dal risultato aggiornato.",
      )
      expect($<HTMLButtonElement>('#lead button').disabled).toBe(true)
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })

    it('confirms a request only on the verdict it was sent from', async () => {
      const answer = holdFetch()
      $('.chip[data-e="1500"]').click()
      const first = $('#cta')
      sendLead()
      $('.chip[data-e="600"]').click()
      expect(badge()).toBe('Fuori ambito')
      answer(codex())
      await vi.waitFor(() => expect(first.classList.contains('done') || $('#cta').classList.contains('done')).toBe(true))
      expect(first.classList.contains('done')).toBe(true)
      expect($('#cta').classList.contains('done')).toBe(false)
      expect($<HTMLButtonElement>('#lead button').disabled).toBe(false)
      expect(fetchSpy).toHaveBeenCalledTimes(1)
    })
  })
})
