import type { Metadata } from 'next'
import type { ReactNode } from 'react'
import { getTranslations } from 'next-intl/server'

// The page is a client component, so its title lives here. Like the sign-in,
// it is not a page to index.
export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('login.verifyEmail')
  return { title: t('title'), robots: { index: false, follow: true } }
}

export default function VerifyEmailLayout({ children }: { children: ReactNode }) {
  return children
}
