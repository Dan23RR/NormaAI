import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, screen } from '@testing-library/react'
import { renderWithIntl } from '@/test/i18n'
import { ToastProvider } from '@/components/ui/Toast'
import AmbitoPage from '../page'

vi.mock('@/components/ambito/clients', () => ({
  loadClients: () =>
    Promise.resolve([{ id: 'c1', name: 'Beta Srl', employee_count: 251, revenue_eur: 20_000_000, jurisdictions: ['IT'] }]),
}))

function type(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

/** The line under the title of the result: the figures it answers. */
const answered = () => document.getElementById('scope-results-title')?.parentElement?.textContent

async function open(address: string) {
  window.history.replaceState(null, '', address)
  Element.prototype.scrollIntoView = vi.fn()
  renderWithIntl(
    <ToastProvider>
      <AmbitoPage />
    </ToastProvider>,
  )
  await act(async () => {}) // the list of clients has arrived
}

describe('scope page', () => {
  beforeEach(async () => {
    await open('/app/ambito')
    type('Dipendenti', '1500')
    type('Ricavi netti annui', '620.000.000')
    fireEvent.click(screen.getByRole('button', { name: 'Verifica l’ambito' }))
  })

  it('takes the verdict away when an answer changes, until the check runs again', () => {
    expect(answered()).toContain('1.500 dipendenti')
    expect(screen.queryByText('Hai cambiato i dati')).toBeNull()

    type('Dipendenti', '10')
    expect(screen.getByText('Hai cambiato i dati')).toBeInTheDocument()
    expect(answered()).toBeUndefined()

    fireEvent.click(screen.getByRole('button', { name: 'Verifica l’ambito' }))
    expect(screen.queryByText('Hai cambiato i dati')).toBeNull()
    expect(answered()).toContain('10 dipendenti')
  })

  it('does not keep the balance sheet total of another company when a client is loaded', () => {
    type('Totale di bilancio', '5.000.000')
    fireEvent.change(document.getElementById('scope-client') as HTMLSelectElement, { target: { value: 'c1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Verifica l’ambito' }))
    expect(answered()).toContain('Beta Srl: 251 dipendenti')
    expect(answered()).not.toContain('5.000.000')
  })

  it('writes the answers after the "#", the part of the address that no server receives', async () => {
    expect(window.location.search).toBe('')
    expect(window.location.hash).toBe('#dip=1500&ricavi=620000000&paese=IT')

    const writeText = vi.fn(() => Promise.resolve())
    vi.stubGlobal('navigator', { clipboard: { writeText } })
    fireEvent.click(screen.getByRole('button', { name: 'Copia il link' }))
    await act(async () => {})
    vi.unstubAllGlobals()
    expect(writeText).toHaveBeenCalledWith(`${window.location.origin}/app/ambito#dip=1500&ricavi=620000000&paese=IT`)
  })

  it('keeps the result when the address jumps inside the page, and follows a link with other answers', () => {
    act(() => {
      window.location.hash = '#main-content'
      window.dispatchEvent(new Event('hashchange'))
    })
    expect(answered()).toContain('1.500 dipendenti')
    act(() => {
      window.location.hash = '#dip=2000&ricavi=620000000'
      window.dispatchEvent(new Event('hashchange'))
    })
    expect(answered()).toContain('2.000 dipendenti')
  })

  it('gives for each field an example of its own when the text is not a number', () => {
    type('Dipendenti', 'abc')
    type('Ricavi netti annui', '4.993 milioni')
    expect(screen.getByText('Scrivi il numero per intero, solo in cifre: per esempio 1.200.')).toBeInTheDocument()
    expect(screen.getByText('Scrivi il numero per intero, solo in cifre: per esempio 4.993.000.000.')).toBeInTheDocument()
  })
})

describe('scope page opened from a copied link', () => {
  // The second form is the one of the links copied until December 2026.
  it.each(['/app/ambito#dip=1500&ricavi=620000000&nome=Alfa+Srl', '/app/ambito?dip=1500&ricavi=620000000&nome=Alfa+Srl'])(
    'reads the answers in %s',
    async (address) => {
      await open(address)
      expect(answered()).toContain('1.500 dipendenti')
      expect(screen.getByLabelText('Dipendenti')).toHaveValue('1.500')
    },
  )
})
