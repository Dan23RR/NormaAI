import type { Citation, QAResponse } from '@/lib/types'

/** Words of a quote that differ from the official wording it almost matched. */
export interface CitationDifference {
  /** The words as the answer quotes them (empty when the quote lacks them). */
  quoted: string
  /** The words of the official text (empty when it has none). */
  official: string
}

/**
 * A citation as the Chiedi page receives it: the base contract of
 * `POST /api/v1/qa` (framework, reference, quote_snippet) plus the optional
 * fields that the SSE `citation` events of `/api/v1/qa/stream` and the demo
 * data carry. `verified` is true only when the backend confirmed the passage
 * in the official text (CoVe); anything else is shown as "Da verificare".
 */
export interface ChiediCitation extends Citation {
  /** True only when the quoted passage was found word for word in the official text. */
  verified?: boolean
  /** CELEX of the act where the passage was found (base act, not a consolidated id). */
  celex?: string | null
  /** EUR-Lex link built by the backend from the CELEX and the language of the text. */
  url?: string | null
  /** Article where the passage really is, e.g. "Art. 50"; the model's own reference stays in `reference`. */
  article?: string | null
  paragraph?: string | null
  /** The exact official wording of the matched passage. */
  official_quote?: string | null
  match?: 'exact' | 'fuzzy' | null
  /** article: in the cited article; framework: elsewhere in the act; any: in another act. */
  level?: 'article' | 'framework' | 'any' | null
  chunk_id?: string | null
  lang?: string | null
  consolidated_as_of?: string | null
  /**
   * The amending act (CELEX and article) whose text the passage was verified in,
   * when the cited article is the one that act quotes and the consolidated text is missing.
   */
  amending_celex?: string | null
  amending_article?: string | null
  /**
   * Set by the verifier only when the quote is NOT verified but a passage almost
   * matched: the official wording, where it is ("Art. 33") and the words that differ.
   */
  near_quote?: string | null
  near_article?: string | null
  differences?: CitationDifference[] | null
  /**
   * Set by the verifier when the quoted wording IS in the official text, but not
   * where the citation points: in another act (`found_in: 'act'`), in another
   * article of the act cited (`'article'`) or in another paragraph of the
   * article cited (`'paragraph'`). Such a citation is not verified (`verified`
   * false); the other `found_*` fields say where the wording really is.
   */
  found_elsewhere?: boolean | null
  found_in?: 'act' | 'article' | 'paragraph' | null
  /** CELEX of the act where the wording is (base act). */
  found_celex?: string | null
  /** Article where the wording is, e.g. "Art. 50". */
  found_article?: string | null
  found_paragraph?: string | null
  /** The official wording found there. */
  found_quote?: string | null
  /** EUR-Lex link to that act. */
  found_url?: string | null
  grounded?: boolean
  /** Document title as the SSE event names it (may be just a framework key). */
  title?: string
}

/** What wrote an answer, as the backend marks it (AI Act, Art. 50(2)). */
export interface GeneratorInfo {
  /** "NormaAI Chiedi". */
  system: string
  /** LLM provider and model that wrote the text; null for an abstention. */
  provider?: string | null
  model?: string | null
}

/** The answer payload with the fields the backend adds beyond `QAResponse`. */
export interface ChiediResponse extends Omit<QAResponse, 'citations'> {
  citations: ChiediCitation[]
  /** Set by the backend when it abstains, e.g. "snc_low_trust" (src/agents/snc_node.py). */
  abstention_reason?: string
  /** Set by the grounding guard when a citation was not found in the retrieved text. */
  grounding_warning?: string
  /** Whether the Chain-of-Verification pipeline ran (SSE `done` event). */
  cove_applied?: boolean
  /** Counters set by the citation verifier. */
  verified_citations?: number
  citations_total?: number
  /**
   * Machine-readable marking of the AI Act, Art. 50(2): true when the text was
   * written by a language model, false for an abstention NormaAI writes itself.
   */
  ai_generated?: boolean
  generator?: GeneratorInfo
  /** Demo data only: example questions offered when the demo does not cover one. */
  suggested_questions?: string[]
  /** Demo data only: the example corpus date. The real one travels in the response metadata. */
  corpus_as_of?: string
}

export type Language = 'it' | 'en'

export type AssistantStatus = 'loading' | 'streaming' | 'done' | 'error'

export interface UserMessage {
  id: string
  role: 'user'
  content: string
  /** ISO timestamp. */
  timestamp: string
}

export interface AssistantMessage {
  id: string
  role: 'assistant'
  status: AssistantStatus
  /** The question this answer replies to, kept for "Riprova". */
  question: string
  language: Language
  /** The answer text, complete or being appended to by the stream. */
  content: string
  data?: ChiediResponse
  error?: string
  /** Backend phase while streaming (draft, planning, verification, revision, validation). */
  phase?: string
  /** Corpus date (ISO) from the response metadata, when the backend exposes it. */
  corpusAsOf?: string
  /** Citations received live from the stream, before the `done` event. */
  streamCitations?: ChiediCitation[]
  /**
   * Answered by the demo: a sample answer prepared in advance, which may not
   * answer the question. Kept with the answer, so that it is still shown as
   * a sample when the conversation is read outside the demo.
   */
  demo?: boolean
  timestamp: string
}

export type ChatMessage = UserMessage | AssistantMessage

export function isAssistant(m: ChatMessage): m is AssistantMessage {
  return m.role === 'assistant'
}

/** The citations an answer carries, final or still arriving. */
export function citationsOf(m: AssistantMessage): ChiediCitation[] {
  return m.data?.citations ?? m.streamCitations ?? []
}
