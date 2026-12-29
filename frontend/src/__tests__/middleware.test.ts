import { describe, expect, it } from 'vitest'
import { NextRequest } from 'next/server'
import { middleware } from '../middleware'

const open = (path: string) => middleware(new NextRequest(`https://normaai.test${path}`))

describe('the language chosen by a link', () => {
  it.each(['en', 'it'])('?lang=%s saves the choice and opens the same page without it', (language) => {
    const res = open(`/metodo?lang=${language}&a=1`)
    expect(res.status).toBe(307)
    expect(res.headers.get('location')).toBe('https://normaai.test/metodo?a=1')
    const cookie = res.headers.get('set-cookie') ?? ''
    expect(cookie).toContain(`normaai.locale=${language}`)
    expect(cookie).toMatch(/Path=\//i)
    expect(cookie).toMatch(/SameSite=lax/i)
  })

  it.each(['/metodo', '/metodo?lang=fr', '/metodo?lang=', '/api/health?lang=en'])('%s goes on as usual', (path) => {
    const res = open(path)
    expect(res.status).toBe(200)
    expect(res.headers.get('set-cookie')).toBeNull()
    expect(res.headers.get('content-security-policy')).toContain("script-src")
  })
})
