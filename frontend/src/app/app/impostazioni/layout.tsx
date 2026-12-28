import type { Metadata } from 'next'
import type { ReactNode } from 'react'
import { getTranslations } from 'next-intl/server'

// The page is a client component, so its title lives here.
export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations('app.nav')
  return { title: t('impostazioni') }
}

export default function SectionLayout({ children }: { children: ReactNode }) {
  return children
}
