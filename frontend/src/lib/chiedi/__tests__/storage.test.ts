import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { QA_STORAGE_KEY, loadMessages, saveMessages } from '../storage'
import type { AssistantMessage, ChatMessage } from '../types'

// happy-dom does not expose the storages as globals.
function memoryStorage(): Storage {
  const store: Record<string, string> = {}
  return {
    getItem: (key: string) => (key in store ? store[key] : null),
    setItem: (key: string, value: string) => {
      store[key] = String(value)
    },
    removeItem: (key: string) => {
      delete store[key]
    },
    clear: () => {
      for (const k of Object.keys(store)) delete store[k]
    },
    key: (i: number) => Object.keys(store)[i] ?? null,
    get length() {
      return Object.keys(store).length
    },
  }
}

const AT = '2026-12-15T10:00:00Z'

function turn(n: number, demo?: boolean): ChatMessage[] {
  const answer: AssistantMessage = {
    id: `a-${n}`,
    role: 'assistant',
    status: 'done',
    question: `Domanda ${n}`,
    language: 'it',
    content: 'Risposta.',
    data: { answer: 'Risposta.', citations: [], confidence_score: 0.9, requires_expert_review: false, related_frameworks: [], caveats: [] },
    timestamp: AT,
    ...(demo === undefined ? {} : { demo }),
  }
  return [{ id: `u-${n}`, role: 'user', content: `Domanda ${n}`, timestamp: AT }, answer]
}

const answers = () => loadMessages('Ricaricata').filter((m): m is AssistantMessage => m.role === 'assistant')

describe('the conversation kept for the tab', () => {
  beforeEach(() => {
    vi.stubGlobal('sessionStorage', memoryStorage())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('keeps whether each answer came from the demo', () => {
    saveMessages([...turn(1, true), ...turn(2, false), ...turn(3)])
    expect(answers().map((m) => m.demo)).toEqual([true, false, undefined])
  })

  it('reads a conversation saved before answers were marked, or marked in another way', () => {
    sessionStorage.setItem(
      QA_STORAGE_KEY,
      JSON.stringify([
        { role: 'user', content: 'Domanda' },
        { role: 'assistant', content: 'Risposta.', data: { answer: 'Risposta.', citations: [] } },
        { role: 'user', content: 'Domanda' },
        { role: 'assistant', content: 'Risposta.', data: { answer: 'Risposta.', citations: [] }, demo: 'yes' },
      ]),
    )
    expect(answers().map((m) => m.demo)).toEqual([undefined, undefined])
  })
})
