'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { useTranslations } from 'next-intl'
import { ListChecks } from 'lucide-react'
import { PageHeader } from '@/components/ui/PageHeader'
import { EmptyState } from '@/components/ui/EmptyState'
import { useToast } from '@/components/ui/Toast'
import { EU_COUNTRY_CODES, ScopeForm } from '@/components/ambito/ScopeForm'
import { SCOPE_RESULTS_TITLE, ScopeResults } from '@/components/ambito/ScopeResults'
import { copyText } from '@/components/ambito/clipboard'
import { loadClients, type ClientOption } from '@/components/ambito/clients'
import { formatDate } from '@/i18n/format'
import { useTextContext } from '@/i18n/useTextContext'
import { assessScope } from '@/lib/scope/rules'
import { EMPTY_INPUT, inputToQuery, queryToInput } from '@/lib/scope/query'
import { assessmentToText } from '@/lib/scope/text'
import type { ScopeAssessment, ScopeInput } from '@/lib/scope/types'
import { LAST_CHECK_ON } from '@/lib/verification'

function canAssess(input: ScopeInput): boolean {
  return (
    input.employees != null ||
    input.turnoverEur != null ||
    input.euTurnoverEur != null ||
    input.ai != null ||
    input.work != null ||
    input.nis != null ||
    input.machinery != null
  )
}

/** The answers in the address, after the "#". Links copied until December 2026 have them after the "?". */
function inputInAddress(): ScopeInput | null {
  return queryToInput(window.location.hash.slice(1)) ?? queryToInput(window.location.search)
}

/**
 * The address with the answers after the "#": a browser keeps that part for itself, so the name and the figures of a
 * company reach no server, neither now nor when the link is opened.
 */
function addressOf(input: ScopeInput): string {
  return `${window.location.origin}${window.location.pathname}#${inputToQuery(input)}`
}

export default function AmbitoPage() {
  const t = useTranslations('ambito')
  const ctx = useTextContext()
  const { toast } = useToast()

  const [input, setInput] = useState<ScopeInput>(EMPTY_INPUT)
  const [assessment, setAssessment] = useState<ScopeAssessment | null>(null)
  const [formError, setFormError] = useState<string | undefined>()
  const [clients, setClients] = useState<ClientOption[]>([])
  const [clientsLoading, setClientsLoading] = useState(true)
  const lastAnswers = useRef('')

  // Follow the address when it comes with answers or changes from outside this page (back, forward, a copied link).
  useEffect(() => {
    const read = () => {
      const next = inputInAddress()
      // Without answers it is the plain page, or a jump inside it ("#main-content").
      if (!next || inputToQuery(next).toString() === lastAnswers.current) return
      lastAnswers.current = inputToQuery(next).toString()
      setInput(next)
      setAssessment(assessScope(next, ctx))
    }
    read()
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [ctx])

  // A language change re-words the result that is on screen.
  useEffect(() => {
    setAssessment((current) => (current ? assessScope(current.input, ctx) : current))
  }, [ctx])

  useEffect(() => {
    let cancelled = false
    loadClients()
      .then((list) => {
        if (!cancelled) setClients(list)
      })
      .catch(() => {
        if (!cancelled) setClients([])
      })
      .finally(() => {
        if (!cancelled) setClientsLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  // The answers changed after a verdict: it goes, as on the two public checkers, until the check runs again.
  const stale = assessment != null && inputToQuery(input).toString() !== inputToQuery(assessment.input).toString()

  const verify = useCallback(() => {
    if (!canAssess(input)) {
      setFormError(t('formError'))
      return
    }
    setFormError(undefined)
    setAssessment(assessScope(input, ctx))
    // The button is far below the result: bring the eye and the focus there.
    requestAnimationFrame(() => {
      const title = document.getElementById(SCOPE_RESULTS_TITLE)
      title?.scrollIntoView({ block: 'start' })
      title?.focus({ preventScroll: true })
    })
    lastAnswers.current = inputToQuery(input).toString()
    // Not with the router, which would ask the server for the page.
    window.history.replaceState(null, '', addressOf(input))
  }, [ctx, input, t])

  const reset = useCallback(() => {
    setAssessment(null)
    setFormError(undefined)
    lastAnswers.current = ''
    window.history.replaceState(null, '', window.location.pathname)
  }, [])

  const loadClient = (id: string) => {
    const c = clients.find((x) => x.id === id)
    if (!c) return
    const country = c.jurisdictions?.find((j) => (EU_COUNTRY_CODES as readonly string[]).includes(j))
    setInput((prev) => ({
      ...prev,
      name: c.name,
      employees: c.employee_count ?? prev.employees,
      turnoverEur: c.revenue_eur ?? prev.turnoverEur,
      // A client has no balance sheet total: the one written for another company does not hold.
      balanceSheetEur: null,
      sector: c.sector ?? prev.sector,
      country: country ?? prev.country,
    }))
  }

  const copyResult = async () => {
    if (!assessment) return
    const ok = await copyText(assessmentToText(assessment, ctx))
    toast(
      ok
        ? { kind: 'ok', title: t('copy.ok') }
        : { kind: 'bad', title: t('copy.failed'), description: t('copy.resultFailed') },
    )
  }

  const copyLink = async () => {
    if (!assessment) return
    const ok = await copyText(addressOf(assessment.input))
    toast(
      ok
        ? { kind: 'ok', title: t('copy.ok') }
        : { kind: 'bad', title: t('copy.failed'), description: t('copy.linkFailed') },
    )
  }

  return (
    <div>
      <PageHeader
        title={t('title')}
        description={t('description')}
        meta={t('meta', { date: formatDate(LAST_CHECK_ON, ctx) })}
      />
      <div className="grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <ScopeForm
            value={input}
            onChange={setInput}
            onSubmit={verify}
            onReset={reset}
            clients={clients}
            clientsLoading={clientsLoading}
            onLoadClient={loadClient}
            error={formError}
          />
        </div>
        <div className="lg:col-span-7">
          {assessment && !stale ? (
            <ScopeResults assessment={assessment} onCopyResult={copyResult} onCopyLink={copyLink} />
          ) : (
            <EmptyState
              icon={<ListChecks className="h-8 w-8" aria-hidden="true" />}
              title={t(stale ? 'changed.title' : 'empty.title')}
              description={t(stale ? 'changed.description' : 'empty.description')}
            />
          )}
        </div>
      </div>
    </div>
  )
}
