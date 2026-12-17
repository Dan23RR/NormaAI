import { describe, expect, it, vi } from 'vitest'
import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { renderWithIntl } from '@/test/i18n'
import type { AssistantMessage } from '@/lib/chiedi/types'
import { AnswerTurn } from '../AnswerTurn'

// Customer test of 15/12/2026: the demo answers every question with an answer
// prepared in advance, chosen from a few words; it showed «Alta affidabilità»
// on an answer that did not answer the question.
const NOTICE = {
  it: 'Risposta di esempio. La demo non legge davvero la tua domanda: guarda solo alcune parole e mostra una risposta preparata in anticipo, che può non rispondere a ciò che hai chiesto.',
  en: 'Sample answer. The demo does not really read your question: it looks at a few words only and shows an answer prepared in advance, which may not answer what you asked.',
}
const LABELS = {
  it: ['Alta affidabilità', 'Affidabilità media', 'Richiede verifica'],
  en: ['High reliability', 'Medium reliability', 'Needs checking'],
}

function message(change: Partial<AssistantMessage> = {}, confidence = 0.94): AssistantMessage {
  return {
    id: 'a-1',
    role: 'assistant',
    status: 'done',
    question: 'Un chatbot deve dichiarare di essere un’IA?',
    language: 'it',
    content: 'Sì, deve dirlo [1].',
    data: {
      answer: 'Sì, deve dirlo [1].',
      citations: [
        { framework: 'AI_ACT', reference: 'art. 50, par. 1', quote_snippet: 'siano informate', celex: '32024R1689', verified: true },
      ],
      confidence_score: confidence,
      requires_expert_review: false,
      related_frameworks: [],
      caveats: [],
    },
    corpusAsOf: '2026-02-28',
    timestamp: '2026-12-15T10:00:00Z',
    ...change,
  }
}

function show(m: AssistantMessage, demo: boolean, language: 'it' | 'en' = 'it') {
  const onCopy = vi.fn()
  renderWithIntl(
    <AnswerTurn
      message={m}
      demo={demo}
      activeIndex={null}
      sourcesOpen={false}
      onToggleSources={vi.fn()}
      onMarkerClick={vi.fn()}
      onSourceSelect={vi.fn()}
      onAsk={vi.fn()}
      onFollowUp={vi.fn()}
      onRetry={vi.fn()}
      onCopy={onCopy}
    />,
    { language },
  )
  return onCopy
}

describe('an answer of the demo', () => {
  it.each([
    ['it', 0.94],
    ['it', 0.7],
    ['it', 0.3],
    ['en', 0.94],
    ['en', 0.3],
  ] as const)('says it is a sample and shows no reliability label (%s, score %s)', (language, score) => {
    show(message({}, score), true, language)
    expect(screen.getByRole('note')).toHaveTextContent(NOTICE[language])
    for (const label of LABELS[language]) expect(screen.queryByText(label)).not.toBeInTheDocument()
    expect(screen.queryByText(String(score))).not.toBeInTheDocument()
  })

  it('keeps the advice to check with a professional', () => {
    show(message({ data: { ...message().data!, requires_expert_review: true } }), true)
    expect(screen.getByText('Verifica con un professionista prima di decidere')).toBeInTheDocument()
  })

  it('is still a sample when the conversation is read outside the demo, and is copied as one', async () => {
    const onCopy = show(message({ demo: true }), false)
    expect(screen.getByRole('note')).toHaveTextContent(NOTICE.it)
    expect(screen.queryByText('Alta affidabilità')).not.toBeInTheDocument()
    expect(screen.getByText(/Corpus al 28 febbraio 2026 \(dati di esempio\)\./)).toBeInTheDocument()
    await userEvent.setup().click(screen.getByRole('button', { name: 'Copia con fonti' }))
    expect(onCopy.mock.calls[0][0]).toMatch(/^Risposta di esempio della demo: preparata in anticipo/)
  })
})

describe('an answer of NormaAI', () => {
  it('shows the reliability as a label, never the number, and no notice', () => {
    show(message(), false)
    expect(screen.getByText('Alta affidabilità')).toBeInTheDocument()
    expect(screen.queryByText('0.94')).not.toBeInTheDocument()
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
  })

  it('keeps its label when read in the demo', () => {
    show(message({ demo: false }), true, 'en')
    expect(screen.getByText('High reliability')).toBeInTheDocument()
    expect(screen.queryByRole('note')).not.toBeInTheDocument()
    expect(screen.queryByText(/sample data/)).not.toBeInTheDocument()
  })
})
