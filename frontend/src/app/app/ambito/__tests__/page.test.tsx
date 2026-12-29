import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, fireEvent, screen } from '@testing-library/react'
import { renderWithIntl } from '@/test/i18n'
import { ToastProvider } from '@/components/ui/Toast'
import AmbitoPage from '../page'

// The address bar: the page writes the answers there, and reads them back when it changes from outside.
const address = vi.hoisted(() => ({ params: new URLSearchParams() }))
vi.mock('next/navigation', () => {
  const router = { replace: (url: string) => { address.params = new URLSearchParams(url.split('?')[1] ?? '') } }
  return { usePathname: () => '/app/ambito', useRouter: () => router, useSearchParams: () => address.params }
})
vi.mock('@/components/ambito/clients', () => ({ loadClients: () => Promise.resolve([]) }))

function type(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

/** The line under the title of the result: the figures it answers. */
const answered = () => document.getElementById('scope-results-title')?.parentElement?.textContent

describe('scope page', () => {
  beforeEach(async () => {
    address.params = new URLSearchParams()
    Element.prototype.scrollIntoView = vi.fn()
    renderWithIntl(
      <ToastProvider>
        <AmbitoPage />
      </ToastProvider>,
    )
    await act(async () => {}) // the list of clients has arrived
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

  it('gives for each field an example of its own when the text is not a number', () => {
    type('Dipendenti', 'abc')
    type('Ricavi netti annui', '4.993 milioni')
    expect(screen.getByText('Scrivi il numero per intero, solo in cifre: per esempio 1.200.')).toBeInTheDocument()
    expect(screen.getByText('Scrivi il numero per intero, solo in cifre: per esempio 4.993.000.000.')).toBeInTheDocument()
  })
})
