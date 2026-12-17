import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act } from 'react'
import { hydrateRoot, type Root } from 'react-dom/client'
import { renderToString } from 'react-dom/server'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { IntlWrapper, renderWithIntl } from '@/test/i18n'
import { CodexForm } from '../CodexForm'

/**
 * The Codex downloads with or without consent; the address, the organisation
 * and the role leave the browser only when the consent box (unticked at the
 * start) is ticked.
 */

let fetchMock: ReturnType<typeof vi.fn>

beforeEach(() => {
  fetchMock = vi.fn(
    async () =>
      new Response(JSON.stringify({ message: 'Scarica il Codex con il pulsante qui sotto.', download_url: '/codex-post-omnibus-2025-2029.pdf' }), {
        status: 200,
      }),
  )
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
})

const sent = () => JSON.parse((fetchMock.mock.calls[0][1] as RequestInit).body as string)

describe('Codex form', () => {
  it('starts with the consent box unticked and the address optional', () => {
    renderWithIntl(<CodexForm />)
    expect(screen.getByRole('checkbox', { name: /Potete scrivermi per email su NormaAI/ })).not.toBeChecked()
    expect(screen.getByRole('textbox', { name: 'Email di lavoro' })).not.toBeRequired()
    expect(screen.getByText('Serve solo se spunti la casella qui sotto.')).toBeInTheDocument()
  })

  it('without consent gives the Codex and sends nothing that identifies the person', async () => {
    const user = userEvent.setup()
    renderWithIntl(<CodexForm />)
    await user.type(screen.getByRole('textbox', { name: 'Email di lavoro' }), 'ada@example.test')
    await user.type(screen.getByRole('textbox', { name: 'Organizzazione' }), 'Rossi S.p.A.')
    await user.click(screen.getByRole('button', { name: 'Scarica il Codex' }))
    expect(await screen.findByRole('link', { name: 'Scarica il Codex (PDF)' })).toHaveAttribute(
      'href',
      '/codex-post-omnibus-2025-2029.pdf',
    )
    expect(sent()).toEqual({ source: 'codex_download', marketing_consent: false, contact_time: '' })
  })

  it('with consent asks for a valid address before sending anything', async () => {
    const user = userEvent.setup()
    renderWithIntl(<CodexForm />)
    await user.click(screen.getByRole('checkbox', { name: /Potete scrivermi/ }))
    expect(screen.getByRole('textbox', { name: /Email di lavoro/ })).toBeRequired()
    await user.click(screen.getByRole('button', { name: 'Scarica il Codex' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Inserisci un indirizzo email valido.')
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('with consent sends the address, the organisation, the role and the choice', async () => {
    const user = userEvent.setup()
    renderWithIntl(<CodexForm />)
    await user.type(screen.getByRole('textbox', { name: 'Email di lavoro' }), 'ada@example.test')
    await user.type(screen.getByRole('textbox', { name: 'Organizzazione' }), 'Rossi S.p.A.')
    await user.click(screen.getByRole('checkbox', { name: /Potete scrivermi/ }))
    await user.click(screen.getByRole('button', { name: 'Scarica il Codex' }))
    await screen.findByRole('link', { name: 'Scarica il Codex (PDF)' })
    expect(sent()).toMatchObject({
      email: 'ada@example.test',
      org_name: 'Rossi S.p.A.',
      role: 'Compliance officer / DPO',
      source: 'codex_download',
      marketing_consent: true,
    })
  })
})

// Customer test of 15/12/2026: a form with no method, sent by the browser
// before React takes the page, puts its fields (the email too) in the address.
describe('Codex form before React takes the page', () => {
  const ui = (
    <IntlWrapper>
      <CodexForm />
    </IntlWrapper>
  )
  let container: HTMLDivElement
  let root: Root | undefined

  beforeEach(() => {
    container = document.createElement('div')
    container.innerHTML = renderToString(ui)
    document.body.appendChild(container)
  })

  afterEach(() => {
    act(() => root?.unmount())
    root = undefined
    container.remove()
  })

  const hydrate = async () => {
    await act(async () => {
      root = hydrateRoot(container, ui)
    })
  }

  it('is sent by the browser only by post, and nothing can be typed, ticked or sent until the page is ready', async () => {
    const form = container.querySelector('form') as HTMLFormElement
    const fieldset = container.querySelector('fieldset') as HTMLFieldSetElement
    expect(form.getAttribute('method')).toBe('post')
    expect(form.getAttribute('action')).toBeNull()
    expect(fieldset.disabled).toBe(true)
    for (const selector of ['#codex-email', '#codex-org', '#codex-role', '#codex-consent', 'button[type="submit"]']) {
      expect(fieldset.contains(container.querySelector(selector)), selector).toBe(true)
    }
    await hydrate()
    expect(container.querySelector('fieldset')).toBe(fieldset)
    expect(fieldset.disabled).toBe(false)
  })

  it('sends what the page shows when the browser restores a ticked box', async () => {
    // The browser may restore the form of an earlier visit before React takes
    // the page. The box starts unticked at every load: the restored tick goes.
    const box = container.querySelector('#codex-consent') as HTMLInputElement
    box.checked = true
    await hydrate()
    expect(box.checked).toBe(false)
    expect(container.querySelector('#codex-email')).not.toBeRequired()
    const form = container.querySelector('form') as HTMLFormElement
    await act(async () => {
      form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    })
    expect(sent()).toEqual({ source: 'codex_download', marketing_consent: false, contact_time: '' })
  })
})
