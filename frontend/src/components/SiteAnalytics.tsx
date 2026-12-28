'use client'

import { Analytics, type BeforeSendEvent } from '@vercel/analytics/react'

/**
 * The address without its query and its fragment. A link received by email
 * carries a code (/codex?lead=...), a password reset a secret token: neither
 * belongs in the statistics.
 */
export function withoutQuery(event: BeforeSendEvent): BeforeSendEvent {
  return { ...event, url: event.url.split(/[?#]/)[0] }
}

/** Cookieless visit statistics. Active once Analytics is enabled on the Vercel project. */
export function SiteAnalytics() {
  return <Analytics beforeSend={withoutQuery} />
}
