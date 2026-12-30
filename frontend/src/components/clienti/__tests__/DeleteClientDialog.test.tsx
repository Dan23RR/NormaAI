import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import { ToastProvider } from '@/components/ui/Toast'
import { renderWithIntl } from '@/test/i18n'
import { DEMO_CLIENTS } from '@/lib/mock-data'
import { DeleteClientDialog } from '../DeleteClientDialog'

const demo = vi.hoisted(() => ({ on: false }))
vi.mock('@/lib/auth', async (original) => ({
  ...(await original<typeof import('@/lib/auth')>()),
  isDemoMode: () => demo.on,
}))

function show(language: 'it' | 'en') {
  renderWithIntl(
    <ToastProvider>
      <DeleteClientDialog open onClose={() => {}} client={{ ...DEMO_CLIENTS[0], org_id: 'demo' }} onDeleted={() => {}} />
    </ToastProvider>,
    { language },
  )
  return screen.getByRole('dialog')
}

describe('DeleteClientDialog', () => {
  beforeEach(() => {
    demo.on = false
  })
  afterEach(() => {
    vi.restoreAllMocks()
  })

  // What the database deletes with a client: alembic 001, 007 and 009 (CASCADE
  // for assessments, alerts and document checks, SET NULL for conversations).
  it.each([
    ['it', /analisi di ambito, gli avvisi e i controlli dei documenti.*Le conversazioni restano.*non si può annullare/],
    ['en', /scope assessments, the alerts and the document checks.*The conversations stay.*cannot be undone/],
  ] as const)('says what goes with the client and what stays (%s)', (language, warning) => {
    expect(show(language)).toHaveTextContent(warning)
  })

  it.each([
    ['it', 'Nella demo il cliente sparisce solo in questa scheda del browser.', /non si può annullare|cancellati/],
    ['en', 'In the demo the client disappears only in this browser tab.', /cannot be undone|deleted too/],
  ] as const)('claims nothing of that in the demo (%s)', (language, warning, real) => {
    demo.on = true
    const dialog = show(language)
    expect(dialog).toHaveTextContent(warning)
    expect(dialog).not.toHaveTextContent(real)
  })
})
