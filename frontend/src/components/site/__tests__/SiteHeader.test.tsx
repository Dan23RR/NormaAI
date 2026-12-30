import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import { renderWithIntl } from '@/test/i18n'
import { SiteHeader } from '../SiteHeader'

// The header reads the session from localStorage, which happy-dom does not provide.
vi.stubGlobal('localStorage', { getItem: () => null, setItem: () => {}, removeItem: () => {}, clear: () => {} })

describe('SiteHeader', () => {
  it('offers the other language, in that language, with a link that works without scripts', () => {
    renderWithIntl(<SiteHeader />)
    for (const link of screen.getAllByRole('link', { name: 'English' })) {
      expect(link).toHaveAttribute('href', '?lang=en')
      expect(link).toHaveAttribute('lang', 'en')
    }
    expect(screen.queryByRole('link', { name: 'Italiano' })).not.toBeInTheDocument()
  })

  it('leads to the free checks, and to no sign-in while there is nothing to sign in to', () => {
    renderWithIntl(<SiteHeader />)
    expect(screen.getAllByRole('link', { name: 'Verifiche' })[0]).toHaveAttribute('href', '/#ambito')
    expect(screen.queryByRole('link', { name: 'Accedi' })).not.toBeInTheDocument()
  })
})
