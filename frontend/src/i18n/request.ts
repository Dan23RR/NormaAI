import { cookies, headers } from 'next/headers'
import { getRequestConfig } from 'next-intl/server'
import { LOCALE_COOKIE, localeOf, requestLanguage } from './config'

/**
 * No locale in the URL: the language comes from the `normaai.locale` cookie
 * ("it" | "en") or, until a visitor chooses one, from the language of the
 * browser; the messages from messages/<lang>.json. `?lang=en` on any page sets
 * the cookie (src/middleware.ts): it is the link to give to an English reader.
 * Every page is rendered per request, which is what reading a cookie implies.
 */
export default getRequestConfig(async () => {
  const store = await cookies()
  const language = requestLanguage(store.get(LOCALE_COOKIE)?.value, (await headers()).get('accept-language'))
  return {
    locale: localeOf(language),
    messages: (await import(`../../messages/${language}.json`)).default,
    timeZone: 'Europe/Rome',
  }
})
